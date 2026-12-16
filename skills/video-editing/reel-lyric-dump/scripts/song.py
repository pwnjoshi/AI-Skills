"""Pick the song section and map its beats.

python song.py SONG.mp3 --out WORK [--start 42.5] [--dur 12]

Without --start, picks the window of --dur seconds with the strongest rhythmic energy (usually the hook)
and snaps it to a beat. Writes WORK/song.wav (the section, 48 kHz stereo) and WORK/song.json:
  {source, start, dur, tempo, beats:[t...], strength:[0..1 per beat], hits:[strong onset times], onsets:[all drum onsets]}
"""
import argparse, json, os, subprocess
import numpy as np
import librosa
from common import ST

def load(path, sr, ss=None, dur=None):
    cmd = ['ffmpeg', '-v', 'error'] + (['-ss', str(ss)] if ss is not None else []) + (['-t', str(dur)] if dur else [])
    cmd += ['-i', path, '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-']
    return np.frombuffer(subprocess.check_output(cmd), np.float32).copy()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('song'); ap.add_argument('--out', required=True)
    ap.add_argument('--start', type=float); ap.add_argument('--dur', type=float, default=ST['pacing']['default_song_s'])
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True); sr = 22050
    y = load(a.song, sr); total = len(y) / sr
    dur = min(a.dur, total)
    if a.start is None:
        env = librosa.onset.onset_strength(y=y, sr=sr); hop = 512 / sr
        rms = librosa.feature.rms(y=y)[0][:len(env)]
        score = env[:len(rms)] * (rms / (rms.max() + 1e-9))
        win = max(1, int(dur / hop)); cs = np.concatenate([[0], np.cumsum(score)])
        means = (cs[win:] - cs[:-win]) / win
        means[:int(3 / hop)] *= 0.85  # slight preference against the intro
        start = float(np.argmax(means) * hop) if len(means) else 0.0
        _, bt = librosa.beat.beat_track(y=y, sr=sr); bts = librosa.frames_to_time(bt, sr=sr)
        if len(bts): start = float(bts[np.argmin(np.abs(bts - start))])
        start = min(max(0.0, start), max(0.0, total - dur))
    else:
        start = a.start
    seg = load(a.song, sr, start, dur)
    perc = librosa.effects.percussive(seg)  # beat-track on drums only: vocals and pads smear the beat
    env = librosa.onset.onset_strength(y=perc, sr=sr); et = librosa.times_like(env, sr=sr)
    tempo, bt = librosa.beat.beat_track(onset_envelope=env, sr=sr, tightness=120)
    beats = librosa.frames_to_time(bt, sr=sr)
    onsets = librosa.onset.onset_detect(onset_envelope=env, sr=sr, units='time')
    strength = []
    for i, b in enumerate(beats):
        e = beats[i + 1] if i + 1 < len(beats) else dur
        m = (et >= b) & (et < e); strength.append(float(env[m].max()) if m.any() else 0.0)
    strength = np.array(strength); strength = (strength / (strength.max() + 1e-9)).round(3).tolist()
    on = librosa.onset.onset_detect(onset_envelope=env, sr=sr, units='time')
    thr = np.percentile(env, 90); hits = [round(float(t), 3) for t in on if env[min(len(env) - 1, int(t * sr / 512))] >= thr]
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(start), '-t', str(dur), '-i', a.song, '-ac', '2', '-ar', '48000',
                    '-af', f'afade=t=out:st={max(0, dur - 0.35)}:d=0.35', os.path.join(a.out, 'song.wav')], check=True)
    info = dict(source=os.path.abspath(a.song), start=round(start, 3), dur=round(dur, 3), tempo=round(float(np.atleast_1d(tempo)[0]), 1),
                beats=[round(float(b), 3) for b in beats], strength=strength, hits=hits,
                onsets=[round(float(t), 3) for t in onsets])
    json.dump(info, open(os.path.join(a.out, 'song.json'), 'w'), indent=1)
    print(f"section {start:.2f}-{start + dur:.2f}s of {total:.1f}s | tempo {info['tempo']} | {len(beats)} beats | {len(hits)} hits")

if __name__ == '__main__':
    main()
