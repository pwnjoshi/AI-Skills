"""Render WORK/plan.json.

python render.py WORK/plan.json --preview 0.5,2.1,5,9.8 [--out WORK/preview.jpg]
python render.py WORK/plan.json --mode trending --out WORK/out/v1   -> v1_post.mp4 (no music) + v1_preview.mp4 (with song)
python render.py WORK/plan.json --mode licensed --out WORK/out/v1   -> v1.mp4 (song mixed in at -14 LUFS)

trending: the song is NOT in the file you post. Upload v1_post.mp4, add the same song from Instagram's audio
library and line it up with the section start written in song.json (Instagram lets you pick the song's start point).
licensed: only for music the user owns or has a licence for.
"""
import argparse, json, math, os, subprocess
import numpy as np, cv2
from PIL import Image, ImageOps
from common import ST, W, H, FPS, color, text_rgba, paste_c

def cover_vf(grade):
    vf = f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1'
    if grade.get('lut'): vf += ",lut3d=file='" + grade['lut'].replace('\\', '/').replace(':', '\\:') + "'"
    c, s = grade.get('contrast', 1), grade.get('saturation', 1)
    if c != 1 or s != 1: vf += f',eq=contrast={c}:saturation={s}'
    return vf

def video_frames(path, src_t, n, grade):
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-ss', f'{src_t:.3f}', '-i', path, '-vf', f'fps={FPS},' + cover_vf(grade),
                                   '-frames:v', str(n), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
    fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
    if len(fr) == 0: fr = np.zeros((1, H, W, 3), np.uint8)
    if len(fr) < n: fr = np.concatenate([fr, np.repeat(fr[-1:], n - len(fr), 0)])
    return fr

_ph = {}
def photo_frame(path, grade):
    if path not in _ph:
        im = ImageOps.fit(ImageOps.exif_transpose(Image.open(path)).convert('RGB'), (W, H), Image.LANCZOS)
        a = np.array(im).astype(np.float32)
        c, s = grade.get('contrast', 1), grade.get('saturation', 1)
        g = a.mean(2, keepdims=True); a = g + (a - g) * s; a = (a - 128) * c + 128
        _ph[path] = np.clip(a, 0, 255).astype(np.uint8)
    return _ph[path]

def zoom(fr, s):
    if abs(s - 1) < 1e-4: return fr
    M = np.float32([[s, 0, W / 2 - s * W / 2], [0, s, H / 2 - s * H / 2]])
    return cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

class R:
    def __init__(self, plan_path):
        self.dir = os.path.dirname(os.path.abspath(plan_path)); self.P = json.load(open(plan_path, encoding='utf-8'))
        self.song = json.load(open(os.path.join(self.dir, 'song.json'))); self.cache = os.path.join(self.dir, '_text')
        self.grade = self.P.get('grade') or ST['grade']; self.n_total = int(round(self.P['dur'] * FPS))

    def overlay(self, fr, t, n):
        for x in self.P['texts']:
            if x['t0'] - 1e-3 <= t < x['t1']:
                if x.get('fx') == 'fontswap' and (n // 3) % 2 == 1:
                    s = ST['text_styles'][x['style']]
                    im = text_rgba(x['text'], x['style'], self.cache, size=int(s['size'] * 1.05), font_key='serif_italic')
                else:
                    im = text_rgba(x['text'], x['style'], self.cache, size=x.get('size'), col=x.get('color'))
                paste_c(fr, im, x['x'], x['y'])
        return fr

    def end_frame(self, t):
        e = self.P['end_card']; fr = np.zeros((H, W, 3), np.uint8)
        k = sum(1 for b in self.song['beats'] if e['t0'] - 0.02 <= b <= t)
        col = e['colors'][k % len(e['colors'])]
        paste_c(fr, text_rgba(e['text'], e['style'], self.cache, col=col), W / 2, H / 2)
        return fr

    def seg_frames(self, s):
        n0, n1 = int(round(s['t0'] * FPS)), int(round(s['t1'] * FPS)); n = max(n1 - n0, 0)
        if n == 0: return n0, []
        if s['kind'] == 'photo': base = [photo_frame(s['path'], self.grade)] * n
        else: base = list(video_frames(s['path'], s['src_t'], n, self.grade))
        if s['mode'] == 'hold':
            pi = ST['pacing']['hold_push_in']; base = [zoom(f, 1 + pi * i / max(n - 1, 1)) for i, f in enumerate(base)]
        elif s['kind'] == 'photo':
            base = [zoom(f, 1.02 + 0.02 * i / max(n - 1, 1)) for i, f in enumerate(base)]
        return n0, base

    def frames(self):
        end = self.P.get('end_card'); end_n = int(round(end['t0'] * FPS)) if end else self.n_total
        n = 0
        for s in self.P['segments']:
            n0, fs = self.seg_frames(s)
            for f in fs:
                if n >= end_n: break
                yield self.overlay(f.copy(), n / FPS, n); n += 1
        last = np.zeros((H, W, 3), np.uint8)
        while n < self.n_total:
            yield self.end_frame(n / FPS) if end else self.overlay(last.copy(), n / FPS, n); n += 1

    def frame_at(self, t):
        n = int(round(t * FPS)); e = self.P.get('end_card')
        if e and t >= e['t0']: return self.end_frame(t)
        s = next((s for s in self.P['segments'] if s['t0'] - 1e-3 <= t < s['t1']), self.P['segments'][-1])
        n0, fs = self.seg_frames(s)
        f = fs[min(max(n - n0, 0), len(fs) - 1)] if fs else np.zeros((H, W, 3), np.uint8)
        return self.overlay(f.copy(), t, n)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('plan'); ap.add_argument('--out'); ap.add_argument('--preview')
    ap.add_argument('--mode', choices=['trending', 'licensed'], default='trending')
    a = ap.parse_args(); r = R(a.plan)
    if a.preview:
        ts = [float(x) for x in a.preview.split(',')]
        tiles = [cv2.resize(r.frame_at(t), (270, 480), interpolation=cv2.INTER_AREA) for t in ts]
        cols = min(6, len(tiles)); rows = math.ceil(len(tiles) / cols); sheet = np.zeros((rows * 480, cols * 270, 3), np.uint8)
        for i, tl in enumerate(tiles): sheet[(i // cols) * 480:(i // cols + 1) * 480, (i % cols) * 270:(i % cols + 1) * 270] = tl
        out = a.out or os.path.join(r.dir, 'preview.jpg'); Image.fromarray(sheet).save(out, quality=88); print('preview', out); return
    base = a.out or os.path.join(r.dir, 'out', 'v1'); os.makedirs(os.path.dirname(os.path.abspath(base)), exist_ok=True)
    vid = base + '_video.mp4'
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', vid], stdin=subprocess.PIPE)
    for i, f in enumerate(r.frames()):
        enc.stdin.write(np.ascontiguousarray(f).tobytes())
        if i % 60 == 0: print(f'{i}/{r.n_total}', flush=True)
    enc.stdin.close(); enc.wait()
    song = os.path.join(r.dir, r.P['song']); lufs = ST['audio']['lufs']
    def mux(out, with_song):
        cmd = ['ffmpeg', '-v', 'error', '-y', '-i', vid]
        if with_song: cmd += ['-i', song, '-map', '0:v', '-map', '1:a', '-af', f'loudnorm=I={lufs}:TP=-1.5', '-c:a', 'aac', '-b:a', '192k', '-shortest']
        subprocess.run(cmd + ['-c:v', 'copy', '-movflags', '+faststart', out], check=True)
    if a.mode == 'trending':
        mux(base + '_post.mp4', False); mux(base + '_preview.mp4', True)
        print(f"done: {base}_post.mp4 (post this, add the song in Instagram from {r.song['start']:.1f}s) and {base}_preview.mp4 (check only)")
    else:
        mux(base + '.mp4', True); print('done:', base + '.mp4')
    os.remove(vid)

if __name__ == '__main__':
    main()
