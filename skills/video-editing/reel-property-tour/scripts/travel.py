"""Travel / year-recap montage renderer (9:16).
Scenes (plan.json): mask_title (big word filled with footage, then opens to full frame), clip (optional title + kicker),
split3 (three stacked strips slide in), end_title, card (dark end card).
Cuts: white flash by default; optional "transition": tiles | strips | slice (plan-level or per scene) breaks the outgoing frame apart over the next shot. Scene lengths are in music beats; cuts snap to detected beats.
Usage: python scripts/travel.py PLAN.json [--preview] [--style style_x.json]   (renders go to out/ beside the plan, or $REEL_OUT)
The style file is style.json in the skill folder unless the plan has "style" or --style is given (plan folder first, then skill folder)."""
import json, os, sys, math
import numpy as np, cv2
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

plan = json.load(open(sys.argv[1], encoding="utf-8")); PREVIEW = "--preview" in sys.argv
P = fx.resolver(sys.argv[1])
OUTD = os.path.dirname(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); os.makedirs(OUTD, exist_ok=True)
STYLE = sys.argv[sys.argv.index("--style") + 1] if "--style" in sys.argv[:-1] else plan.get("style", "style.json")
st = json.load(open(P(STYLE), encoding="utf-8"))
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"])
C = {k: tuple(v) for k, v in st["colors"].items()}
root = P(plan.get("footage_dir") or ""); mus = P(plan["music"]["path"])
SRC = lambda p: p if os.path.isabs(p) or not root else os.path.join(root, p)   # footage_dir + src, or src relative to the plan
if not os.path.exists(mus): raise SystemExit("music not found: " + mus)

# ---- timeline from beats
bt = fx.beats(mus, plan["music"]["start"], plan["max_seconds"] + 4)
step = float(np.median(np.diff(bt))); t0 = bt[0]
grid = [t0 - step * k for k in range(int(t0 / step), 0, -1)] + bt  # extend grid back toward 0
def beat_time(i): return grid[i] if i < len(grid) else grid[-1] + (i - len(grid) + 1) * step
cuts = [0.0]; bi = 0
for sc in plan["scenes"]:
    bi += sc["beats"]; cuts.append(beat_time(bi + plan.get("lead_beats", 0)))
cuts[-1] = min(cuts[-1], plan["max_seconds"]); DUR = cuts[-1]; N = int(DUR * FPS)
print("cuts", [round(c, 2) for c in cuts])

def grade(img):
    g = st["grade"]; x = img.astype(np.float32)
    x = (x - 128) * g["contrast"] + 128 + g["lift"]
    x[..., 2] *= g["warm"]; x[..., 0] *= 2 - g["warm"]
    if "tint" in g: x *= np.float32(g["tint"][::-1]) / 255   # optional RGB multiply (e.g. teal night look)
    hsv = cv2.cvtColor(np.clip(x, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] *= g["sat"]; x = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    return np.clip(x * VIG, 0, 255).astype(np.uint8)
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (1 - st["grade"]["vignette"] * (((_xx - W / 2) / W) ** 2 + ((_yy - H / 2) / H) ** 2) * 2.2)[..., None]

def load(sc, n, w=W, h=H):
    return fx.read_clip(P(SRC(sc["src"])), sc.get("ss", 0), n, w, h, FPS, sc.get("speed", 1.0), sc.get("cx", 0.5))

def title_img(text, kind, size, color, track=0.12, glow=None):
    f = F(kind, size); ws = [f.getbbox(ch)[2] - f.getbbox(ch)[0] for ch in text]; sp = int(size * track)
    tw = sum(ws) + sp * (len(text) - 1); bb = f.getbbox(text); pad = 40
    im = Image.new("RGBA", (tw + 2 * pad, bb[3] + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = pad
    if glow:
        g = Image.new("RGBA", im.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g); xx = pad
        for ch, w_ in zip(text, ws): gd.text((xx - f.getbbox(ch)[0], pad), ch, font=f, fill=glow + (200,)); xx += w_ + sp
        from PIL import ImageFilter; im.alpha_composite(g.filter(ImageFilter.GaussianBlur(14)))
    for ch, w_ in zip(text, ws): d.text((x - f.getbbox(ch)[0], pad), ch, font=f, fill=color + (255,)); x += w_ + sp
    return im

_TITLES = {}
def overlay_title(img, sc, lt, ln):
    if "title" not in sc: return img
    t = sc["title"]; layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    p_in = fx.ease_out(lt / 0.5); p_out = 1 - fx.clamp01((lt - (ln - 0.25)) / 0.25)
    a = p_in * p_out; y = H * t.get("y", 0.5) + (1 - p_in) * 40
    if t.get("scrim"):   # soft dark band behind the label so it reads on bright shots
        yc = H * t.get("y", 0.5) + 40; band = np.exp(-((np.arange(H, dtype=np.float32) - yc) / 230) ** 2)[:, None, None]
        img = (img.astype(np.float32) * (1 - t["scrim"] * a * band)).astype(np.uint8)
    key = (t["text"], t.get("font", "serif"), t.get("size", 150), t.get("color", "gold"), t.get("track", 0.12))
    if key not in _TITLES:
        size = key[2]
        while True:   # shrink long titles until they fit inside 90% of the frame width
            im = title_img(t["text"], key[1], size, C[key[3]], key[4], C["shadow"])
            if im.width - 80 <= W * 0.90 or size <= 60: break
            size = int(size * 0.92)
        _TITLES[key] = im
    im = _TITLES[key]
    fx.paste(layer, im, W / 2, y, 1.0 + 0.04 * lt / max(ln, 1e-3), 0, a)
    if t.get("kicker"):   # small second line: above (default) or below the title, any font/colour from the style
        kk = ("k", t["kicker"], t.get("kicker_font", "sans"), t.get("kicker_size", 40), t.get("kicker_color", "white"))
        if kk not in _TITLES: _TITLES[kk] = title_img(t["kicker"], kk[2], kk[3], C[kk[4]], t.get("kicker_track", 0.35 if kk[2] == "sans" else 0.04), C["shadow"])
        k = _TITLES[kk]; below = t.get("kicker_pos") == "below"
        ky = y + im.height / 2 + k.height / 2 - 60 if below else y - im.height / 2 - 10
        fx.paste(layer, k, W / 2, ky + (1 - p_in) * 20, 1.0, 0, fx.clamp01((lt - 0.15) / 0.4) * p_out * 0.95)
    return fx.composite(img, layer)

def scene_frames(sc, n):
    kind = sc["type"]
    if kind in ("clip", "end_title"):
        fr = load(sc, n); out = []
        for i, f in enumerate(fr):
            lt = i / FPS; z = 1 + sc.get("push", 0.06) * lt / (n / FPS)
            g = grade(fx.zoom(f, z))
            if kind == "end_title": g = (g * (1 - 0.45 * fx.ease_io(lt / 0.8))).astype(np.uint8)
            out.append(overlay_title(g, sc, lt, n / FPS))
        return out
    if kind == "card":   # plain end card: dark background + title/kicker (e.g. brand and tagline)
        bg = np.full((H, W, 3), C[sc.get("bg", "dark")][::-1], np.uint8)
        return [overlay_title(bg, sc, i / FPS, n / FPS) for i in range(n)]
    if kind == "mask_title":
        fr = load(sc, n); out = []; t = sc["text"]; hold = sc.get("hold", 0.55)
        msz = sc.get("size", 470); mask_im = title_img(t, "heavy", msz, (255, 255, 255), 0.02)
        while mask_im.width - 80 > W * 0.94 and msz > 120: msz = int(msz * 0.92); mask_im = title_img(t, "heavy", msz, (255, 255, 255), 0.02)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); fx.paste(lay, mask_im, W / 2, H / 2)
        base_m = np.asarray(lay)[..., 3].astype(np.float32) / 255
        for i, f in enumerate(fr):
            lt = i / FPS; p = fx.clamp01((lt - hold * n / FPS) / ((1 - hold) * n / FPS))
            sc_ = 1.0 + 0.05 * lt + 14 * fx.ease_io(p) ** 2.2
            m = cv2.warpAffine(base_m, np.float32([[sc_, 0, (1 - sc_) * W / 2], [0, sc_, (1 - sc_) * H / 2]]), (W, H), flags=cv2.INTER_LINEAR)[..., None]
            m = np.maximum(m, fx.ease_io((p - 0.55) / 0.45))
            bg = np.full_like(f, C["paper"][::-1]) if sc.get("bg") == "paper" else np.zeros_like(f)
            g = grade(fx.zoom(f, 1.15 - 0.1 * lt / (n / FPS)))
            out.append((g * m + bg * (1 - m)).astype(np.uint8))
        return out
    if kind == "split3":
        hs = [H // 3, H // 3, H - 2 * (H // 3)]; gap = st["split"]["gap"]
        strips = [load(c, n, W, h) for c, h in zip(sc["clips"], hs)]; out = []
        for i in range(n):
            lt = i / FPS; img = np.full((H, W, 3), C["dark"][::-1], np.uint8); y = 0
            for k, (s, h) in enumerate(zip(strips, hs)):
                p = fx.ease_out((lt - k * st["split"]["stagger"]) / st["split"]["slide_s"])
                dx = int((1 - p) * W * (1 if k % 2 == 0 else -1))
                g = grade_strip(s[i], h); x0 = max(dx, 0); x1 = min(W + dx, W)
                if x1 > x0: img[y:y + h, x0:x1] = g[:, x0 - dx:x1 - dx]
                y += h
            for k in (1, 2): yy = sum(hs[:k]); img[yy - gap // 2: yy + gap // 2] = C["dark"][::-1]
            out.append(overlay_title(img, sc, lt, n / FPS))
        return out
    raise SystemExit("unknown scene " + kind)

def grade_strip(f, h):
    g = st["grade"]; x = (f.astype(np.float32) - 128) * g["contrast"] + 128 + g["lift"]
    x[..., 2] *= g["warm"]; x[..., 0] *= 2 - g["warm"]; return np.clip(x, 0, 255).astype(np.uint8)

# ---- beat-synced break-apart transitions (opt-in: "transition" on a scene or the plan; default "flash" = unchanged)
TR = {"s": 0.3, "tiles": {"cols": 4, "rows": 7, "gap": 8, "stagger": 0.45, "dist": 1.0, "seed": 7},
      "strips": {"n": 6, "stagger": 0.25}, "slice": {"angle": 20, "gap": 0.35, "edge": 0.6},
      "sfx": {"tiles": "click", "strips": "whoosh", "slice": "whoosh"}, "sfx_db": -13, "bg": "dark"}
TR.update(st.get("transitions", {}))
def tr_kind(sc): return sc.get("transition", plan.get("transition", "flash"))

def tr_frame(prev, cur, p, kind, k):
    """Outgoing frame `prev` breaks apart over incoming frame `cur`; p = 0..1 progress."""
    if p >= 1: return cur
    out = cur.copy()
    if kind == "tiles":
        c = TR["tiles"]; cols, rows, gap = c["cols"], c["rows"], c["gap"]
        rng = np.random.default_rng(c["seed"] + k); order = rng.permutation(cols * rows) / max(cols * rows - 1, 1)
        dirs = rng.integers(0, 4, cols * rows); tw, th = W / cols, H / rows
        dark = np.array(C[TR["bg"]][::-1], np.uint8)
        # cracks: thin dark grid lines appear first, then tiles leave in shuffled order
        crack = fx.clamp01(p / 0.15)
        qs = [fx.clamp01((p - order[t] * c["stagger"]) / (1 - c["stagger"])) for t in range(cols * rows)]
        for t in sorted(range(cols * rows), key=lambda t: qs[t]):   # still tiles first, moving tiles drawn on top
            i, j = t % cols, t // cols; x0, y0, x1, y1 = int(i * tw), int(j * th), int((i + 1) * tw), int((j + 1) * th)
            q = qs[t]; e = q * q   # ease-in: tiles accelerate away
            if e >= 0.999: continue
            tile = prev[y0:y1, x0:x1]; g = int(gap * crack / 2)
            if g: tile = tile[g:tile.shape[0] - g, g:tile.shape[1] - g]
            s = 1 - 0.55 * e; tws, ths = max(2, int(tile.shape[1] * s)), max(2, int(tile.shape[0] * s))
            if (tws, ths) != (tile.shape[1], tile.shape[0]): tile = cv2.resize(tile, (tws, ths), interpolation=cv2.INTER_AREA)
            d = e * c["dist"] * H; dx, dy = [(d, 0), (-d, 0), (0, d), (0, -d)][dirs[t]]
            cx, cy = (x0 + x1) / 2 + dx, (y0 + y1) / 2 + dy; px, py = int(cx - tws / 2), int(cy - ths / 2)
            ax0, ay0, ax1, ay1 = max(px, 0), max(py, 0), min(px + tws, W), min(py + ths, H)
            if ax1 <= ax0 or ay1 <= ay0: continue
            if q <= 0 and g: out[y0:y1, x0:x1] = dark   # gap lines between still-whole tiles
            out[ay0:ay1, ax0:ax1] = tile[ay0 - py:ay1 - py, ax0 - px:ax1 - px]
        return out
    if kind == "strips":
        c = TR["strips"]; n = c["n"]; sw = W / n
        for i in range(n):
            q = fx.clamp01((p - i / max(n - 1, 1) * c["stagger"]) / (1 - c["stagger"])); dy = int(q ** 1.6 * H) * (1 if i % 2 == 0 else -1)
            x0, x1 = int(i * sw), int((i + 1) * sw)
            if abs(dy) >= H: continue
            if dy >= 0: out[dy:, x0:x1] = prev[:H - dy, x0:x1]
            else: out[:H + dy, x0:x1] = prev[-dy:, x0:x1]
        return out
    if kind == "slice":
        c = TR["slice"]; a = math.radians(c["angle"]) * (1 if k % 2 else -1)
        side = (_yy - H / 2) - math.tan(a) * (_xx - W / 2) < 0          # True = upper piece
        e = fx.ease_io(p); d = e * c["gap"] * H + e * e * H * 0.9          # pieces part, then fly off along the cut
        ux, uy = math.cos(a), math.sin(a); nx, ny = -uy, ux
        for sgn, m in ((1, side), (-1, ~side)):
            ox, oy = sgn * (ux * d * 0.6) - sgn * nx * d * 0.25, sgn * (uy * d * 0.6) - sgn * ny * d * 0.25
            M = np.float32([[1, 0, ox], [0, 1, oy]])
            piece = cv2.warpAffine(prev, M, (W, H), borderMode=cv2.BORDER_CONSTANT)
            mm = cv2.warpAffine(m.astype(np.uint8), M, (W, H), flags=cv2.INTER_NEAREST).astype(bool)
            out[mm] = piece[mm]
        if p < 0.35:   # short bright edge along the cut line
            line = np.abs((_yy - H / 2) - math.tan(a) * (_xx - W / 2)) < 3 + 10 * p
            al = c["edge"] * (1 - p / 0.35); out[line] = (out[line] * (1 - al) + 255 * al).astype(np.uint8)
        return out
    raise SystemExit("unknown transition " + kind)

def flash(img, a): return (img.astype(np.float32) * (1 - a) + 255 * a).astype(np.uint8) if a > 0.01 else img

def grain(img, amt, rng=np.random.default_rng(3)):
    if amt <= 0: return img
    n = rng.normal(0, amt, (H // 2, W // 2, 1)).astype(np.float32); n = cv2.resize(n, (W, H))[..., None]
    return np.clip(img.astype(np.float32) + n, 0, 255).astype(np.uint8)

# ---- render
frames_idx = [(int(round(cuts[k] * FPS)), int(round(cuts[k + 1] * FPS))) for k in range(len(plan["scenes"]))]
if PREVIEW:
    shots = []
    for k, (sc, (a, b)) in enumerate(zip(plan["scenes"], frames_idx)):
        n = b - a; fr = scene_frames(sc, n)
        if k > 0 and tr_kind(sc) != "flash":   # opt-in transitions: also show the break-apart mid-way (default plans unchanged)
            shots.append(tr_frame(last, fr[0], 0.45, tr_kind(sc), k))
        shots += [fr[n // 4], fr[int(n * 0.8)]]; last = fr[-1]
    fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 4); print("preview written"); sys.exit()

tmp = os.path.join(OUTD, "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for k, (sc, (a, b)) in enumerate(zip(plan["scenes"], frames_idx)):
    n = b - a; fr = scene_frames(sc, n); print(f"scene {k} {sc['type']} {n}f"); tk = tr_kind(sc) if k > 0 else "flash"
    for i, f in enumerate(fr):
        a_fl = st["flash"]["amount"] * max(0, 1 - i / (st["flash"]["s"] * FPS)) if (k > 0 and sc.get("flash", True) and tk == "flash") else 0
        if tk != "flash" and i < TR["s"] * FPS: f = tr_frame(last, f, (i + 1) / (TR["s"] * FPS), tk, k)
        if k == len(plan["scenes"]) - 1: f = (f * (1 - fx.clamp01((i - (n - 12)) / 12))).astype(np.uint8)
        enc.write(grain(flash(f, a_fl), st["grade"]["grain"]))
    last = fr[-1]
enc.close()

mix = fx.Mix(DUR); mix.music(mus, plan["music"]["start"], 0, 0.05, 1.0)
for k, sc in enumerate(plan["scenes"]):
    if sc.get("sfx"): mix.add(fx.load_audio(P(st["sfx"][sc["sfx"]])), cuts[k] - 0.12, st["sfx_db"])
    tk = tr_kind(sc) if k > 0 else "flash"; ts = sc.get("transition_sfx", plan.get("transition_sfx", "auto"))
    if tk != "flash" and ts != "none" and not sc.get("sfx"):   # break-apart SFX on the beat (scene's own sfx wins)
        name = TR["sfx"][tk] if ts == "auto" else ts
        path = st["sfx"].get(name) or "assets/sfx/%s.wav" % name
        mix.add(fx.load_audio(P(path)), cuts[k] - (0.0 if name == "click" else 0.08), TR["sfx_db"])
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); mix.mux(tmp, out, st["lufs"]); print("wrote", out)
