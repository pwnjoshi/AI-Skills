"""Scan folders of clips and photos and rank them.

python clips.py FOLDER_OR_FILE [...] --out WORK [--max 80] [--videos-only | --photos-only]

Per item: duration, sharpness, brightness, motion; for videos the best 1.5 s window (sharp, lit, not shaky).
Writes WORK/clips.json (best first) and WORK/clips_sheet.jpg (numbered thumbnails) - look at the sheet and drop
anything that should not be in the reel (other people's faces without consent, private screens, duplicates).
"""
import argparse, json, os, subprocess
import numpy as np, cv2
from PIL import Image, ImageOps
from common import ffprobe_json

VID = ('.mp4', '.mov', '.m4v', '.mkv', '.webm', '.avi', '.3gp')
IMG = ('.jpg', '.jpeg', '.png', '.webp')
TW, TH = 144, 256
YUNET = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'models', 'face_detection_yunet.onnx')
if os.path.exists(YUNET) and hasattr(cv2, 'FaceDetectorYN_create'):
    _DET = ('yunet', cv2.FaceDetectorYN_create(YUNET, '', (360, 640), 0.7))
elif hasattr(cv2, 'CascadeClassifier'):
    _DET = ('haar', cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, 'haarcascade_frontalface_default.xml')))
else:
    _DET = (None, None)  # OpenCV 5 without the YuNet model: faces unknown, autoplan uses a safe default text position

def faces_in(rgb):
    """normalized [x, y, w, h] face boxes on a 360x640 cover-cropped frame; None when no detector is available"""
    kind, det = _DET
    if kind is None: return None
    if kind == 'yunet':
        _, fs = det.detect(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)); fs = [] if fs is None else [f[:4] for f in fs]
    else:
        fs = det.detectMultiScale(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), 1.1, 5, minSize=(36, 36))
    return [[round(float(x) / 360, 3), round(float(y) / 640, 3), round(float(w) / 360, 3), round(float(h) / 640, 3)] for x, y, w, h in fs]

def frame_at(path, t):
    vf = 'scale=360:640:force_original_aspect_ratio=increase,crop=360:640'
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-ss', f'{t:.2f}', '-i', path, '-vf', vf, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
    return np.frombuffer(raw, np.uint8).reshape(640, 360, 3) if len(raw) == 360 * 640 * 3 else None

def frames(path, fps=2):
    vf = f'fps={fps},scale={TW}:{TH}:force_original_aspect_ratio=increase,crop={TW}:{TH}'
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', path, '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
    return np.frombuffer(raw, np.uint8).reshape(-1, TH, TW, 3)

def metrics(f):
    g = cv2.cvtColor(f, cv2.COLOR_RGB2GRAY)
    return cv2.Laplacian(g, cv2.CV_64F).var(), g.mean()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('inputs', nargs='+'); ap.add_argument('--out', required=True); ap.add_argument('--max', type=int, default=80)
    ap.add_argument('--videos-only', action='store_true'); ap.add_argument('--photos-only', action='store_true')
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    paths = []
    for p in a.inputs:
        if os.path.isdir(p):
            for dp, _, fs in os.walk(p):
                paths += [os.path.join(dp, f) for f in sorted(fs) if f.lower().endswith(VID + IMG)]
        elif p.lower().endswith(VID + IMG): paths.append(p)
    if a.videos_only: paths = [p for p in paths if p.lower().endswith(VID)]
    if a.photos_only: paths = [p for p in paths if p.lower().endswith(IMG)]
    print(f'scanning {len(paths)} files...', flush=True)
    items = []
    for p in paths:
        try:
            if p.lower().endswith(IMG):
                im = ImageOps.exif_transpose(Image.open(p)).convert('RGB'); w, h = im.size
                f = np.array(ImageOps.fit(im, (TW, TH))); sh, br = metrics(f)
                items.append(dict(path=os.path.abspath(p), kind='photo', dur=None, w=w, h=h, sharp=sh, bright=br, motion=0.0, best_t=0.0, thumb=f,
                                  faces=faces_in(np.array(ImageOps.fit(im, (360, 640))))))
            else:
                info = ffprobe_json(p); dur = float(info['format'].get('duration', 0) or 0)
                if dur < 0.5: continue
                fr = frames(p)
                if len(fr) == 0: continue
                ms = np.array([metrics(x) for x in fr]); mot = np.abs(np.diff(fr.astype(np.float32), axis=0)).mean((1, 2, 3)); mot = np.r_[mot[:1] if len(mot) else [0.0], mot]  # no free pass for the first sample
                sc = np.log1p(ms[:, 0]) * np.clip((ms[:, 1] - 20) / 60, 0, 1) * np.clip(1.4 - mot / 40, 0.2, 1)
                win = 3; best = int(np.argmax(np.convolve(sc, np.ones(win) / win, 'valid'))) if len(sc) >= win else int(np.argmax(sc))
                k = min(best + 1, len(fr) - 1)
                vs = [s for s in info['streams'] if s['codec_type'] == 'video'][0]
                items.append(dict(path=os.path.abspath(p), kind='video', dur=round(dur, 2), w=vs.get('width'), h=vs.get('height'),
                                  sharp=float(ms[:, 0].mean()), bright=float(ms[:, 1].mean()), motion=float(mot.mean()), best_t=round(best / 2, 2), thumb=fr[k]))
                bf = frame_at(p, best / 2); items[-1]['faces'] = faces_in(bf) if bf is not None else []
        except Exception as e:
            print('skip', p, '-', e)
    for it in items:
        it['score'] = round(float(np.log1p(it['sharp']) * np.clip((it['bright'] - 20) / 60, 0.1, 1) * (1.15 if it['kind'] == 'video' else 1.0)), 3)
    items.sort(key=lambda x: -x['score']); items = items[:a.max]
    cols = 10; rows = max(1, (len(items) + cols - 1) // cols); sheet = np.zeros((rows * TH, cols * TW, 3), np.uint8)
    for i, it in enumerate(items):
        it['id'] = i; t = it.pop('thumb').copy()
        cv2.rectangle(t, (0, 0), (52, 24), (0, 0, 0), -1)
        cv2.putText(t, str(i), (4, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255) if it['kind'] == 'video' else (80, 220, 255), 2, cv2.LINE_AA)
        sheet[(i // cols) * TH:(i // cols + 1) * TH, (i % cols) * TW:(i % cols + 1) * TW] = t
        for k in ('sharp', 'bright', 'motion'): it[k] = round(it[k], 1)
    Image.fromarray(sheet).save(os.path.join(a.out, 'clips_sheet.jpg'), quality=85)
    json.dump(items, open(os.path.join(a.out, 'clips.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    nv = sum(i['kind'] == 'video' for i in items)
    print(f'{len(items)} items ({nv} videos, {len(items) - nv} photos) -> clips.json, clips_sheet.jpg (white id = video, yellow = photo)')

if __name__ == '__main__':
    main()
