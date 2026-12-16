"""Audio QA for a cut. Run after cut.py / fix.py and before rendering.

python qa.py WORK_DIR                 -> transcript + loud non-word sounds (coughs, clicks, stutters)
python qa.py WORK_DIR --spec 24.0-25.7 36.0-37.0   -> labelled spectrogram sheet(s) at WORK_DIR/qa_spec.png

Reading a spectrogram: speech = horizontal harmonic stripes; cough/click/breath = vertical
broadband smear with no stripes; a cut click = a thin full-height vertical line.
"""
import argparse, json, os, subprocess
import numpy as np

def _font():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in json.load(open(os.path.join(here, '..', 'style.json'), encoding='utf-8'))['fonts']['text']:
        p = p if os.path.isabs(p) else os.path.join(here, '..', p)
        if os.path.exists(p): return p
    return None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('work'); ap.add_argument('--spec', nargs='*')
    ap.add_argument('--voice', default='voice.wav'); ap.add_argument('--timeline', default='timeline.json')
    a = ap.parse_args()
    T = json.load(open(os.path.join(a.work, a.timeline))); W = T['words']
    SR = 16000
    x = np.frombuffer(subprocess.check_output(['ffmpeg', '-v', 'error', '-i', os.path.join(a.work, a.voice), '-ac', '1', '-ar', str(SR), '-f', 's16le', '-']), np.int16) / 32768
    if not a.spec:
        print('TRANSCRIPT:\n' + ' '.join(w[0] for w in W))
        db = np.array([20 * np.log10(np.sqrt(np.mean(x[i:i + 320] ** 2)) + 1e-9) for i in range(0, len(x) - 320, 160)])
        t = np.arange(len(db)) * 0.01; inw = np.zeros(len(db), bool)
        for w in W: inw[(t >= w[1] - 0.06) & (t <= w[2] + 0.06)] = True
        bad = (db > -24) & ~inw; out, s = [], None
        for i, b in enumerate(bad):
            if b and s is None: s = i
            if not b and s is not None:
                if i - s >= 4: out.append((s / 100, i / 100, float(db[s:i].max())))
                s = None
        print('\nLOUD NON-WORD SOUNDS (check each with --spec):')
        for s, e, p in out:
            ctx = ' '.join(w[0] for w in W if s - 1.0 < w[1] < e + 1.0)
            print(f'  {s:6.2f}-{e:6.2f}s  peak {p:5.1f} dB   ...{ctx}...')
        if not out: print('  none')
        # stutters: same word twice in a row
        rep = [(W[i][1], W[i][0]) for i in range(len(W) - 1) if W[i][0].lower().strip(',.?!') == W[i + 1][0].lower().strip(',.?!')]
        print('\nREPEATED WORDS:', rep or 'none')
        return
    import librosa, cv2
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(_font(), 15) if _font() else ImageFont.load_default(); rows = []
    for rg in a.spec:
        t0, t1 = map(float, rg.split('-')); seg = x[int(t0 * SR):int(t1 * SR)]
        S = np.clip((librosa.amplitude_to_db(np.abs(librosa.stft(seg, n_fft=512, hop_length=64))) + 80) / 80, 0, 1)[::-1]
        px = 700; img = cv2.applyColorMap((S * 255).astype(np.uint8), cv2.COLORMAP_MAGMA)[:, :, ::-1]
        img = cv2.resize(img, (max(50, int((t1 - t0) * px)), 240))
        im = Image.new('RGB', (img.shape[1], 300), 'white'); im.paste(Image.fromarray(img)); d = ImageDraw.Draw(im)
        for tt in np.arange(np.ceil(t0 * 10) / 10, t1, 0.1):
            X = (tt - t0) * px; d.line([(X, 240), (X, 248)], fill='black'); d.text((X + 2, 248), f'{tt:.1f}', font=f, fill='black')
        for w in W:
            if t0 <= w[1] < t1:
                X = (w[1] - t0) * px; d.line([(X, 0), (X, 240)], fill=(0, 255, 0)); d.text((X + 2, 274), w[0], font=f, fill='blue')
        rows.append(im)
    sheet = Image.new('RGB', (max(r.width for r in rows), sum(r.height for r in rows)), 'white'); y = 0
    for r in rows: sheet.paste(r, (0, y)); y += r.height
    p = os.path.join(a.work, 'qa_spec.png'); sheet.save(p); print('wrote', p)

if __name__ == '__main__':
    main()
