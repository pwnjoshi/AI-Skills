"""Transcribe the sung lyrics of WORK/song.wav with word timings, for the user to check.

python lyrics.py WORK [--lang hi] [--model small] [--no-separate] [--prompt "known lyric words"]

1. If demucs is installed (and not --no-separate), isolates the vocals first - much better on music.
2. faster-whisper draft with word timestamps (language forced if --lang is given) + the sung regions.
Sung lyrics transcribe badly (esp. Hindi/Punjabi): treat the output as a DRAFT and confirm every word with the user.
3. With the confirmed lyrics in a text file (one sung line per line, romanized or not):
   python lyrics.py WORK --text lyrics.txt
   times every word to the vocal onsets in its sung region. Writes WORK/lyrics.json {"words":[{"text","start","end"}]}.
"""
import argparse, glob, importlib.util, json, os, subprocess, sys
import numpy as np
import common  # utf-8 console

def pcm16k(path):
    return np.frombuffer(subprocess.check_output(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-']), np.float32).copy()

def vocal_map(path):
    """Sung regions (start, end) and vocal onset times from the (isolated) vocal track."""
    import librosa
    y = np.frombuffer(subprocess.check_output(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', '22050', '-f', 'f32le', '-']), np.float32).copy()
    sr = 22050; hop = 512
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]; t = librosa.times_like(rms, sr=sr, hop_length=hop)
    act = rms > max(rms.max() * 0.12, np.percentile(rms, 40))
    regions = []; s0 = None
    for i, on in enumerate(act):
        if on and s0 is None: s0 = t[i]
        if not on and s0 is not None:
            regions.append([s0, t[i]]); s0 = None
    if s0 is not None: regions.append([s0, t[-1]])
    merged = []
    for r in regions:
        if merged and r[0] - merged[-1][1] < 0.3: merged[-1][1] = r[1]
        else: merged.append(r)
    merged = [[round(a, 3), round(b, 3)] for a, b in merged if b - a >= 0.15]
    on = librosa.onset.onset_detect(y=y, sr=sr, hop_length=hop, units='time', backtrack=True)
    return merged, [round(float(x), 3) for x in on]

PIN = __import__('re').compile(r'^\[\s*([\d.]+)\s*-\s*([\d.]+)\s*\]\s*(.*)$')

def align_lines(lines, regions, onsets):
    """Put each user line into one sung region (in order) and each word on a vocal onset inside it.
    A line written "[5.6-6.3] words" is pinned to that time range instead."""
    pinned = {}
    for i, l in enumerate(lines):
        m = PIN.match(l)
        if m: pinned[i] = (float(m.group(1)), float(m.group(2))); lines[i] = m.group(3)
    free = [i for i in range(len(lines)) if i not in pinned]
    regions = [list(r) for r in regions if not any(a < r[1] and r[0] < b for a, b in pinned.values())]
    regs = _fit(regions, len(free))
    spans = {}
    for i, r in zip(free, regs): spans[i] = r
    spans.update(pinned)
    return _place([lines[i] for i in sorted(spans)], [spans[i] for i in sorted(spans)], onsets)

def _fit(regions, n):
    regions = [list(r) for r in regions]
    if not regions: return []
    while len(regions) < n:  # split the longest region
        i = max(range(len(regions)), key=lambda k: regions[k][1] - regions[k][0]); a, b = regions[i]
        regions[i:i + 1] = [[a, (a + b) / 2], [(a + b) / 2, b]]
    while len(regions) > n and len(regions) > 1:  # merge the closest pair
        i = min(range(len(regions) - 1), key=lambda k: regions[k + 1][0] - regions[k][1])
        regions[i:i + 2] = [[regions[i][0], regions[i + 1][1]]]
    return regions

def _place(lines, regions, onsets):
    words = []
    for line, (a, b) in zip(lines, regions):
        ws = line.split(); n = len(ws)
        if not n: continue
        inside = [o for o in onsets if a - 0.05 <= o < b]
        if len(inside) >= n:
            idx = np.linspace(0, len(inside) - 1, n).round().astype(int); starts = [inside[i] for i in idx]
        else:
            starts = list(np.linspace(a, b, n + 1)[:-1])
        for k, w in enumerate(ws):
            e = starts[k + 1] if k + 1 < n else b
            words.append(dict(text=w, start=round(float(starts[k]), 3), end=round(float(max(e, starts[k] + 0.12)), 3)))
    return words

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('work'); ap.add_argument('--lang'); ap.add_argument('--model', default='small')
    ap.add_argument('--no-separate', action='store_true'); ap.add_argument('--prompt')
    ap.add_argument('--text', help='file with the corrected lyrics, one sung line per line: re-time them to the vocals and skip whisper')
    a = ap.parse_args(); song = os.path.join(a.work, 'song.wav'); src = song
    sep_v = glob.glob(os.path.join(a.work, '_sep', 'htdemucs', '*', 'vocals.wav'))
    if sep_v and not a.no_separate: src = sep_v[0]
    elif not a.no_separate:
        if importlib.util.find_spec('demucs') is None:
            print('demucs not installed - using the full mix (less accurate). Install: pip install -r scripts/requirements-vocals.txt')
        else:
            sep = os.path.join(a.work, '_sep')
            subprocess.run([sys.executable, '-m', 'demucs', '--two-stems', 'vocals', '-n', 'htdemucs', '-o', sep, song], check=True)
            hits = glob.glob(os.path.join(sep, 'htdemucs', '*', 'vocals.wav'))
            if hits: src = hits[0]; print('vocals isolated:', src)
    regions, onsets = vocal_map(src)
    if a.text:
        lines = [l.strip() for l in open(a.text, encoding='utf-8') if l.strip()]
        words = align_lines(lines, regions, onsets)
        out = dict(lang=a.lang, source=os.path.basename(src), mode='aligned-from-text', words=words, vocal_regions=regions)
        json.dump(out, open(os.path.join(a.work, 'lyrics.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f'{len(lines)} lines -> {len(regions)} sung regions, {len(words)} words timed:')
        for w in words: print(f"  {w['start']:6.2f}-{w['end']:6.2f}  {w['text']}")
        return
    from faster_whisper import WhisperModel
    m = WhisperModel(a.model, compute_type='int8')
    segs, info = m.transcribe(pcm16k(src), language=a.lang, word_timestamps=True, condition_on_previous_text=False,
                              initial_prompt=a.prompt, vad_filter=False, beam_size=5, no_speech_threshold=0.9, log_prob_threshold=-3)
    words = []
    for s in segs:
        for w in (s.words or []):
            t = w.word.strip()
            if t: words.append(dict(text=t, start=round(w.start, 3), end=round(w.end, 3), prob=round(w.probability, 2)))
    out = dict(lang=info.language, source=os.path.basename(src), mode='draft-transcript', words=words, vocal_regions=regions,
               note='DRAFT. Sung lyrics transcribe badly: confirm every word with the user, then write the real lines to lyrics.txt '
                    '(one sung line per line) and run: lyrics.py WORK --text lyrics.txt')
    json.dump(out, open(os.path.join(a.work, 'lyrics.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'language {info.language} ({info.language_probability:.2f}) - DRAFT, {len(words)} words:')
    for w in words: print(f"  {w['start']:6.2f}-{w['end']:6.2f}  {w['text']}   (conf {w['prob']})")
    print('sung regions (one lyric line each):', ', '.join(f'{x:.2f}-{y:.2f}' for x, y in regions))

if __name__ == '__main__':
    main()
