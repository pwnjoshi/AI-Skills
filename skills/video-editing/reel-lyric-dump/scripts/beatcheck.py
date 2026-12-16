"""Verify that the cuts in a RENDERED video land on the beat.

python beatcheck.py WORK/plan.json WORK/out/v1_preview.mp4 [--clicks WORK/out/v1_clicks.mp4]

Checks two things: every planned cut time sits on the beat grid (a beat or an exact burst subdivision), and the
rendered video really cuts at that frame (found by frame difference; 1 frame at 30 fps = 33 ms). Prints PASS/FAIL.
--clicks writes a copy with a click on every cut mixed over the song: if the clicks sit on the drums,
the edit is on the beat. Listen to it before delivering.
"""
import argparse, json, os, subprocess
import numpy as np
from common import FPS

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('plan'); ap.add_argument('video'); ap.add_argument('--clicks')
    ap.add_argument('--div', type=int, default=8); ap.add_argument('--verbose', action='store_true')
    a = ap.parse_args(); D = os.path.dirname(os.path.abspath(a.plan)); P = json.load(open(a.plan, encoding='utf-8'))
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', a.video, '-vf', 'scale=90:160', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'])
    f = np.frombuffer(raw, np.uint8).reshape(-1, 160, 90).astype(np.float32)
    d = np.abs(np.diff(f, axis=0)).mean((1, 2))
    thr = max(20.0, 3.0 * float(np.percentile(d, 25)))  # 25th pct = in-shot motion; the median is inflated by bursts
    ec = P['end_card']['t0'] if P.get('end_card') else len(f) / FPS
    stop = int(round(ec * FPS)) + 1  # the end card flips colour on every beat by design: ignore what follows it
    cut_frames = [i + 1 for i in np.where(d > thr)[0] if i + 1 <= stop]
    planned_t = [s['t0'] for s in P['segments'][1:]] + ([ec] if P.get('end_card') else [])
    grid = np.array(P.get('grid') or [])
    fine = np.array(sorted({g0 + (g1 - g0) * q / a.div for g0, g1 in zip(grid, grid[1:]) for q in range(a.div)} | set(grid)))
    if not len(cut_frames): print('no cuts detected'); return
    # 1) are the planned cut times on the music? (beat or exact subdivision)
    plan_off = np.array([np.min(np.abs(fine - t)) for t in planned_t]) if len(fine) else np.zeros(len(planned_t))
    on_main = sum(np.min(np.abs(grid - t)) < 0.002 for t in planned_t) if len(grid) else 0
    # 2) does the rendered video actually cut where the plan says? (exact frame, +-1 tolerated for rounding)
    miss, late = [], []
    for t in planned_t:
        pf = int(round(t * FPS)); near = [c for c in cut_frames if abs(c - pf) <= 1]
        if not near: miss.append(round(t, 3))
        elif min(abs(c - pf) for c in near) == 1: late.append(round(t, 3))
    extra = [c for c in cut_frames if all(abs(c - int(round(t * FPS))) > 1 for t in planned_t)]
    print(f'planned cuts: {len(planned_t)} | on the beat grid: {(plan_off < 0.002).sum()}/{len(planned_t)} | on a main beat: {on_main}')
    print(f'found in the video at the planned frame: {len(planned_t) - len(miss) - len(late)}, 1 frame off: {len(late)}, missing: {len(miss)}')
    if miss: print('MISSING cuts (s) - check the clip actually changes there:', miss[:20])
    print(f'other big frame changes (text pops, flicker, fast motion), not cuts: {len(extra)}', [round(c / FPS, 2) for c in extra][:200] if a.verbose else '')
    ok = (plan_off < 0.002).all() and not miss
    print('BEAT SYNC: PASS' if ok else 'BEAT SYNC: FAIL')
    cuts = np.array([int(round(t * FPS)) for t in planned_t if round(t, 3) not in miss]) / FPS
    if a.clicks:
        sr = 48000; n = int(len(f) / FPS * sr) + sr; clk = np.zeros(n, np.float32)
        tone = (np.sin(2 * np.pi * 2200 * np.arange(int(0.012 * sr)) / sr) * np.hanning(int(0.012 * sr))).astype(np.float32) * 0.6
        for c in cuts:
            i = int(c * sr); clk[i:i + len(tone)] += tone[:max(0, min(len(tone), n - i))]
        tmp = os.path.join(D, '_clicks.f32'); open(tmp, 'wb').write(clk.tobytes())
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.video, '-f', 'f32le', '-ar', str(sr), '-ac', '1', '-i', tmp, '-i', os.path.join(D, P['song']),
                        '-filter_complex', '[2:a]volume=0.8[s];[1:a]aresample=48000[c];[s][c]amix=inputs=2:normalize=0[a]',
                        '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-shortest', a.clicks], check=True)
        os.remove(tmp); print('click check video:', a.clicks)

if __name__ == '__main__':
    main()
