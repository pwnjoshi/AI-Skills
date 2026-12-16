"""Tight-cut talking-head takes into one graded 1080x1920 base + voice + word timeline.

python cut.py --out WORK_DIR [--mirror] [--speed 1.1] [--grade none] take1.mp4 take2.mp4 ...

Per take: whisper word timings + speech energy -> keep only regions that contain words
(drops coughs, clicks, breaths, the hand-reaching-for-phone tail), remove pauses, pad,
snap to frames. Then grade + (optional) un-mirror, join, speed up, and re-transcribe the
joined voice so captions match the final audio.

Outputs in WORK_DIR: base.mov (video only), voice.wav (mono 48k), timeline.json
  timeline.json = {"takes": [[start,end],...], "words": [[word,start,end],...], "sources": [...]}
"""
import argparse, json, os, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
STYLE = json.load(open(os.path.join(HERE, '..', 'style.json'), encoding='utf-8'))
FPS = STYLE['fps']; W, H = STYLE['size']

def sh(cmd): subprocess.run(cmd, check=True)
def pcm(path, sr, extra=None):
    cmd = ['ffmpeg', '-v', 'error', '-i', path, '-vn', '-ac', '1', '-ar', str(sr)] + (extra or []) + ['-f', 'f32le', '-']
    return np.frombuffer(subprocess.check_output(cmd), np.float32).copy()

_model = None
def whisper(a16, prompt=None):
    global _model
    from faster_whisper import WhisperModel
    if _model is None: _model = WhisperModel('small.en', compute_type='int8')
    segs, _ = _model.transcribe(a16, word_timestamps=True, initial_prompt=prompt)
    return [[w.word.strip(), round(w.start, 3), round(w.end, 3)] for s in segs for w in s.words]

def regions(a16, thr_below_p90=26, merge=0.12):
    hop = 160
    e = np.array([np.sqrt(np.mean(a16[i:i + 320] ** 2) + 1e-12) for i in range(0, max(1, len(a16) - 320), hop)])
    db = np.convolve(20 * np.log10(e), np.ones(3) / 3, 'same')
    on = db > np.percentile(db, 90) - thr_below_p90
    reg, s = [], None
    for i, v in enumerate(on):
        t = i * 0.01
        if v and s is None: s = t
        if not v and s is not None: reg.append([s, t]); s = None
    if s is not None: reg.append([s, len(on) * 0.01])
    out = []
    for r in reg:
        if out and r[0] - out[-1][1] < merge: out[-1][1] = r[1]
        else: out.append(r)
    return [r for r in out if r[1] - r[0] > 0.05]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('takes', nargs='+'); ap.add_argument('--out', required=True)
    ap.add_argument('--mirror', action='store_true', help='front-camera footage: flip horizontally')
    ap.add_argument('--speed', type=float, default=STYLE['cut']['speed'])
    ap.add_argument('--grade', default='style', help="'style' = style.json grade, 'none', or an ffmpeg filter chain")
    ap.add_argument('--prompt', default=None, help='whisper vocabulary hint, e.g. product names')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True); C = STYLE['cut']
    TMP = os.path.join(a.out, '_parts'); os.makedirs(TMP, exist_ok=True)
    grade = STYLE['grade']['chain'] if a.grade == 'style' else ('' if a.grade == 'none' else a.grade)
    SR = 48000; parts_v, voice, report, take_lens = [], [], [], []
    fr = lambda x: round(x * FPS) / FPS
    for n, src in enumerate(a.takes, 1):
        a16 = pcm(src, 16000)
        words = whisper(a16, a.prompt)
        if not words: print(f'take {n}: no speech, skipped'); continue
        w0, w1 = words[0][1], words[-1][2]
        keep = []
        for s, e in regions(a16):
            if e < w0 - 0.3 or s > w1 + 0.35: continue            # before speech / phone-reach tail
            if not any(w[1] < e and w[2] > s for w in words): continue  # no word inside -> cough/click/breath
            keep.append([max(0, s - C['pre_pad']), min(e + C['post_pad'], w1 + 0.35)])
        segs = []
        for s, e in keep:
            if segs and s <= segs[-1][1]: segs[-1][1] = max(segs[-1][1], e)
            else: segs.append([s, e])
        segs = [[fr(s), fr(e)] for s, e in segs if fr(e) - fr(s) >= 2 / FPS]
        report.append({'take': src, 'text': ' '.join(w[0] for w in words), 'segments': segs})
        # video: to 30 fps first, then frame-exact select
        sel = '+'.join(f'between(t,{s - 0.001:.4f},{e - 0.5 / FPS:.4f})' for s, e in segs)
        vf = f"fps={FPS},select='{sel}',setpts=N/{FPS}/TB,scale={W}:{H}:flags=lanczos" + (',hflip' if a.mirror else '') + (',' + grade if grade else '') + ',format=yuv420p'
        out_v = os.path.join(TMP, f'take{n:02d}.mov'); parts_v.append(out_v)
        script = os.path.join(TMP, f'take{n:02d}.vf'); open(script, 'w').write(vf)
        sh(['ffmpeg', '-v', 'error', '-y', '-i', src, '-/vf', script, '-an', '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', out_v])
        a48 = pcm(src, SR); nf = int(C['fade_ms'] / 1000 * SR); fi = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, nf))
        tl = 0
        for s, e in segs:
            c = a48[int(round(s * SR)):int(round(e * SR))].copy()
            c[:nf] *= fi; c[-nf:] *= fi[::-1]; voice.append(c); tl += e - s
        take_lens.append(tl)
        print(f'take {n}: kept {tl:.2f}s in {len(segs)} pieces | {report[-1]["text"]}', flush=True)
    lst = os.path.join(TMP, 'list.txt')
    open(lst, 'w').write(''.join(f"file '{os.path.basename(p)}'\n" for p in parts_v))
    joined = os.path.join(a.out, 'joined.mov')
    sh(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', joined])
    sh(['ffmpeg', '-v', 'error', '-y', '-i', joined, '-vf', f'setpts=PTS/{a.speed}', '-r', str(FPS), '-an', '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', os.path.join(a.out, 'base.mov')])
    raw = os.path.join(a.out, 'voice_cut.f32'); open(raw, 'wb').write(np.concatenate(voice).astype(np.float32).tobytes())
    sh(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', raw, '-af', f'atempo={a.speed}', '-c:a', 'pcm_s16le', os.path.join(a.out, 'voice.wav')])
    os.remove(raw); os.remove(joined)
    takes, t = [], 0
    for L in take_lens: takes.append([t / a.speed, (t + L) / a.speed]); t += L
    v16 = pcm(os.path.join(a.out, 'voice.wav'), 16000)
    words = whisper(v16, a.prompt)
    json.dump({'takes': takes, 'words': words, 'sources': report}, open(os.path.join(a.out, 'timeline.json'), 'w'), indent=1)
    print(f'\nbase: {takes[-1][1]:.2f}s | final transcript:\n' + ' '.join(w[0] for w in words))

if __name__ == '__main__':
    main()
