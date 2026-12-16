"""Mix voice + music + SFX for a paper-lime reel and mux with the rendered video.

python mix.py WORK/plan.json --video WORK/out/v1_video.mp4 --out WORK/out/v1.mp4

Needs WORK/events.json (written by render.py). Plan keys used:
  "voice": "voice.wav"
  "music": {"path": "...", "start": 80}                (the user's own track; optional)
  "sfx":   {"whoosh": "...", "pop": "...", "end": "..."} (the user's own SFX; each optional)
Levels come from style.json -> audio.
"""
import argparse, json, os, subprocess
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
AU = json.load(open(os.path.join(HERE, '..', 'style.json'), encoding='utf-8'))['audio']
SR = 48000

def load(path, ss=None, dur=None, af=None):
    cmd = ['ffmpeg', '-v', 'error']
    if ss is not None: cmd += ['-ss', str(ss)]
    if dur is not None: cmd += ['-t', str(dur)]
    cmd += ['-i', path] + (['-af', af] if af else []) + ['-ac', '1', '-ar', str(SR), '-f', 'f32le', '-']
    return np.frombuffer(subprocess.check_output(cmd), np.float32).copy()
def rms_db(x): return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
def gain(x, db): return x * 10 ** (db / 20)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('plan'); ap.add_argument('--video', required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    D = os.path.dirname(os.path.abspath(a.plan)); P = json.load(open(a.plan, encoding='utf-8'))
    pth = lambda p: p if os.path.isabs(p) else os.path.join(D, p)
    E = json.load(open(os.path.join(D, 'events.json')))
    total = E['total']; N = int(total * SR); end_start = E['end_start']

    v = load(pth(P.get('voice', 'voice.wav')), af=AU['voice_chain'])
    for s0, s1 in E['takes']:  # 15 ms fades at every cut
        n = int(0.015 * SR); i = int(s0 * SR); j = int(s1 * SR)
        if i + n < len(v): v[i:i+n] *= 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n))
        if n < j <= len(v): v[j-n:j] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, n))
    v = gain(v, AU['voice_rms_dbfs'] - rms_db(v[np.abs(v) > 0.003]))
    voice = np.zeros(N, np.float32); voice[:min(N, len(v))] = v[:N]

    music = np.zeros(N, np.float32)
    if P.get('music'):
        m = load(pth(P['music']['path']), ss=P['music'].get('start', 0), dur=total)
        m = np.pad(m, (0, max(0, N - len(m))))[:N]
        m = gain(m, AU['music_rms_dbfs'] + P['music'].get('db', 0) - rms_db(m[:int(min(20, total) * SR)]))
        tt = np.arange(N) / SR; env = np.clip(tt / 0.4, 0, 1)
        if end_start is not None:
            env = env * (1 + (10 ** (AU['music_end_boost_db'] / 20) - 1) * np.clip((tt - end_start + 0.2) / 0.6, 0, 1))
        env = env * np.clip((total - tt) / 1.1, 0, 1); music = (m * env).astype(np.float32)

    sfx = np.zeros(N, np.float32); S = P.get('sfx', {})
    def put(path, t, db):
        s = load(pth(path)); loud = s[np.abs(s) > 1e-3]
        s = gain(s, db - rms_db(loud if len(loud) else s)); i = max(0, int(t * SR)); j = min(N, i + len(s))
        if j > i: sfx[i:j] += s[:j - i]
    segs = E['segments']
    if S.get('whoosh'):
        for k in range(1, len(segs)):
            if segs[k]['kind'] != segs[k-1]['kind'] or segs[k]['kind'] == 'paper': put(S['whoosh'], segs[k]['a'] - 0.18, AU['whoosh_db'])
    if S.get('pop'):
        for t in E['pops']: put(S['pop'], t - 0.02, AU['pop_db'])
    if S.get('end') and end_start is not None: put(S['end'], end_start, AU['end_db'])

    mix = voice + music + sfx; mix = mix / max(1.0, np.abs(mix).max() / 0.95)
    raw = os.path.join(D, '_mix.f32'); wav = os.path.splitext(a.out)[0] + '_mix.wav'
    open(raw, 'wb').write(mix.astype(np.float32).tobytes())
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', raw,
                    '-af', f"loudnorm=I={AU['lufs']}:TP=-1.5:LRA=9", '-ar', str(SR), wav], check=True)
    os.remove(raw)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.video, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                    '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', a.out], check=True)
    print('mixed', a.out)

if __name__ == '__main__':
    main()
