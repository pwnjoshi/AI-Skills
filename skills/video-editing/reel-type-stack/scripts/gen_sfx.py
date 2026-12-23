"""Make simple royalty-free sound effects (synthesised, no samples) into ../assets/sfx/.
Run once: python scripts/gen_sfx.py   (existing files are kept, so your own sounds with the same names win)."""
import os, wave
import numpy as np
SR = 48000
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sfx")
rng = np.random.default_rng(7)
t = lambda d: np.arange(int(d * SR)) / SR
def env(n, a, r): x = np.arange(n) / SR; return np.minimum(x / a, 1) * np.exp(-x / r)
def noise(n): return rng.standard_normal(n)
def lowpass(x, k):  # moving-average low-pass, k samples
    return np.convolve(x, np.ones(k) / k, mode="same")
def pop():
    x = t(0.12); f = 900 * np.exp(-x * 30) + 180
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(x), 0.002, 0.03)
def click():
    n = int(0.03 * SR); return (noise(n) - lowpass(noise(n), 4)) * env(n, 0.0005, 0.004)
def whoosh():
    n = int(0.55 * SR); x = np.arange(n) / n; w = np.sin(np.pi * x) ** 2
    out = np.zeros(n); seg = 2400
    for i in range(0, n, seg):   # sweep the low-pass cut-off up then down
        k = int(40 - 34 * np.sin(np.pi * i / n)); out[i:i + seg] = lowpass(noise(min(seg, n - i)), max(k, 2))
    return out * w
def flash():
    n = int(0.35 * SR); hi = noise(n) - lowpass(noise(n), 3)
    return hi * env(n, 0.001, 0.05) + 0.5 * np.sin(2 * np.pi * 3200 * t(0.35)) * env(n, 0.001, 0.02)
def magic():
    x = t(1.0); out = np.zeros(len(x))
    for f in (1568, 2093, 2637, 3136, 3951):
        st = rng.uniform(0, 0.5); e = np.where(x > st, np.exp(-(x - st) / 0.18), 0)
        out += np.sin(2 * np.pi * f * x) * e
    return out * np.minimum(x / 0.02, 1)
def suspense():
    x = t(2.0); return (np.sin(2 * np.pi * 55 * x) + 0.4 * np.sin(2 * np.pi * 82.4 * x)) * np.minimum(x / 1.2, 1) * np.exp(-np.maximum(x - 1.6, 0) / 0.1)
SOUNDS = {"pop": pop, "click": click, "whoosh": whoosh, "flash": flash, "magic": magic, "suspense": suspense}
def write(path, y):
    y = y / (np.abs(y).max() + 1e-9) * 0.8; s = (np.repeat(y[:, None], 2, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(s.tobytes())
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, fn in SOUNDS.items():
        p = os.path.join(OUT, name + ".wav")
        if os.path.exists(p): print("kept", p); continue
        write(p, fn()); print("made", p)
