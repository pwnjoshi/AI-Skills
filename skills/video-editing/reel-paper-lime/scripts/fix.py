"""Remove time ranges (final-timeline seconds) from base.mov + voice.wav, keep everything in sync,
remap take boundaries and re-transcribe. Use for coughs/stutters/clicks QA finds or the user reports.

python fix.py WORK_DIR 0.0-0.33 12.80-13.20 [--prompt "..."]
Writes base.mov / voice.wav / timeline.json in place (previous versions kept as *_prevN.*).
"""
import argparse, json, os, shutil, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cut import whisper, pcm, FPS

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('work'); ap.add_argument('ranges', nargs='+'); ap.add_argument('--prompt')
    a = ap.parse_args(); w = a.work
    fr = lambda x: round(x * FPS) / FPS
    cuts = sorted((fr(float(r.split('-')[0])), fr(float(r.split('-')[1]))) for r in a.ranges)
    D = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', os.path.join(w, 'base.mov')]))
    keep, t = [], 0.0
    for s, e in cuts:
        if s > t: keep.append((t, s))
        t = max(t, e)
    keep.append((t, fr(D)))
    def mp(x):
        sh_ = 0
        for s, e in cuts:
            if x >= e: sh_ += e - s
            elif x > s: return s - sh_
        return x - sh_
    n = 1
    while os.path.exists(os.path.join(w, f'base_prev{n}.mov')): n += 1
    for f in ('base.mov', 'voice.wav', 'timeline.json'):
        shutil.copy(os.path.join(w, f), os.path.join(w, f.replace('.', f'_prev{n}.')))
    SR = 48000; v = pcm(os.path.join(w, f'voice_prev{n}.wav'), SR)
    nf = int(0.01 * SR); fi = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, nf)); parts = []
    for s, e in keep:
        c = v[int(round(s * SR)):int(round(e * SR))].copy(); c[:nf] *= fi; c[-nf:] *= fi[::-1]; parts.append(c)
    raw = os.path.join(w, 'fix.f32'); open(raw, 'wb').write(np.concatenate(parts).tobytes())
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', raw, '-c:a', 'pcm_s16le', os.path.join(w, 'voice.wav')], check=True)
    os.remove(raw)
    sel = '+'.join(f'between(t,{s - 0.001:.4f},{e - 0.5 / FPS:.4f})' for s, e in keep)
    os.makedirs(os.path.join(w, '_parts'), exist_ok=True); vf = os.path.join(w, '_parts', 'fix.vf'); open(vf, 'w').write(f"select='{sel}',setpts=N/{FPS}/TB")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(w, f'base_prev{n}.mov'), '-/vf', vf, '-an', '-r', str(FPS), '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', os.path.join(w, 'base.mov')], check=True)
    T = json.load(open(os.path.join(w, f'timeline_prev{n}.json')))
    T['takes'] = [[mp(x), mp(y)] for x, y in T['takes']]; T['takes'][-1][1] = mp(D)
    T['words'] = whisper(pcm(os.path.join(w, 'voice.wav'), 16000), a.prompt)
    json.dump(T, open(os.path.join(w, 'timeline.json'), 'w'), indent=1)
    print(f'removed {sum(e - s for s, e in cuts):.2f}s -> {mp(D):.2f}s\n' + ' '.join(x[0] for x in T['words']))

if __name__ == '__main__':
    main()
