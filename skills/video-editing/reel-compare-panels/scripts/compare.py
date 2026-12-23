"""Compare panels / before-after renderer (9:16).
Two modes (plan["mode"]):
  side   - paper background (white / beige / dark, procedural texture), two-line header (bold sans + italic serif),
           two rounded video panels side by side playing clip A and clip B in sync, a label above each
           (left small muted, right bold accent), staggered slide-in, optional pulse on panel B, optional CTA pill.
  reveal - clip A full frame with a small centred label, then a wipe or white flash to clip B with its label,
           optional italic serif end title.
Text never leaves the frame: labels / CTA shrink to a minimum size, then end with an ellipsis; header lines and the
end title shrink to a minimum, then wrap onto two lines, then get an ellipsis. Characters the style fonts lack
(CJK, Devanagari, ...) switch that text to a fallback font from style.json fonts.fallback.
Audio: song if given, else clip audio ("clip_audio": true), else SFX only / a silent track (no loudnorm on silence).
Usage: python scripts/compare.py PLAN.json [--preview]   (renders go to out/ beside the plan, or $REEL_OUT)"""
import json, os, sys, math, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
plan = json.load(open(sys.argv[1], encoding="utf-8")); PREVIEW = "--preview" in sys.argv
OUTD = os.path.dirname(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); os.makedirs(OUTD, exist_ok=True)
st = json.load(open(os.path.join(HERE, plan.get("style", "style.json")), encoding="utf-8"))
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"]); P = fx.resolver(sys.argv[1])
MODE = plan.get("mode", "side"); DUR = float(plan.get("seconds", 10)); N = int(round(DUR * FPS))
if MODE not in ("side", "reveal"): raise SystemExit("mode must be side or reveal")
A, B = plan["a"], plan["b"]
for c in (A, B):
    c["src"] = P(c["src"])   # absolute paths pass through; relative ones start from the plan folder
    if not os.path.exists(c["src"]): raise SystemExit("clip not found: " + c["src"])
    c["ss"] = max(0.0, float(c.get("ss", 0) or 0))
if plan.get("tone", "white") not in st["tones"]: raise SystemExit(f'tone must be one of {", ".join(st["tones"])} (got "{plan.get("tone")}")')
if plan.get("accent", "orange") not in st["accents"]: raise SystemExit(f'accent must be one of {", ".join(st["accents"])} (got "{plan.get("accent")}")')
TONE = st["tones"][plan.get("tone", "white")]; ACC = tuple(st["accents"][plan.get("accent", "orange")])
LIGHT = sum(TONE["bg"]) > 300
bgr = lambda rgb: np.array(rgb[::-1], np.float32)

# ---------------------------------------------------------------- music beats (snap reveal switch / pulse to the beat)
song = plan.get("music")
if song: song["path"] = P(song["path"])
BEATS = []
if song and plan.get("snap", True):   # cached per song/start; the preview never runs librosa (slow first call) and uses the cache if present
    bkey = f'{os.path.abspath(song["path"])}|{song.get("start", 0)}|{DUR}'; bcache = os.path.join(OUTD, "_beats.json")
    try: BEATS = json.load(open(bcache)).get(bkey, []) if os.path.exists(bcache) else []
    except Exception: BEATS = []
    if not BEATS and not PREVIEW:
        try:
            BEATS = fx.beats(song["path"], song.get("start", 0), DUR + 1)
            c = json.load(open(bcache)) if os.path.exists(bcache) else {}; c[bkey] = BEATS; json.dump(c, open(bcache, "w"))
        except Exception as e: print("beat detection skipped:", e)
def snap(t):
    if not BEATS: return t
    b = min(BEATS, key=lambda x: abs(x - t)); return b if abs(b - t) < 0.4 else t

# ---------------------------------------------------------------- fonts with glyph fallback
_cmaps, _fonts, _warned = {}, {}, set()
def _font_file(name):   # "file.ttc#1" -> (path, face index); bare names are looked up in assets/fonts, $FONT_DIR and the OS font folders
    n, _, idx = name.partition("#"); return (n if os.path.isabs(n) else fx._index().get(os.path.basename(n).lower(), n)), int(idx or 0)
try: import fontTools; HAVE_FT = True
except ImportError: HAVE_FT = False   # optional (pip install fonttools): without it non-Latin text is not switched to a fallback font
def _cmap(path, idx):
    if (path, idx) not in _cmaps:
        try:
            from fontTools.ttLib import TTFont
            _cmaps[(path, idx)] = set((TTFont(path, fontNumber=idx, lazy=True).getBestCmap() or {}).keys())
        except Exception: _cmaps[(path, idx)] = None
    return _cmaps[(path, idx)]
def font_for(kind, size, text):
    """the style font for `kind` if it has every glyph of `text`, else the first fallback font that does."""
    if not HAVE_FT: return F(kind, size)
    need = {ord(ch) for ch in text if not ch.isspace()} | {0x2026}
    cands = [_font_file(n) for n in st["fonts"][kind]] + [_font_file(n) for n in st["fonts"].get("fallback", [])]
    for path, idx in cands:
        if not os.path.exists(path): continue
        cm = _cmap(path, idx)
        if cm is not None and need <= cm:
            if (path, idx, size) not in _fonts: _fonts[(path, idx, size)] = ImageFont.truetype(path, size, index=idx)
            return _fonts[(path, idx, size)]
    if text not in _warned: _warned.add(text); print(f'warning: no installed font draws every character of "{text}"; missing ones show as boxes')
    return F(kind, size)

# ---------------------------------------------------------------- text fitting (never wider than max_w)
def ellipsize(text, width, max_w):
    if width(text) <= max_w: return text
    while len(text) > 1 and width(text.rstrip() + "\u2026") > max_w: text = text[:-1]
    return text.rstrip() + "\u2026"

def fit_line(text, kind, size, min_size, max_w, width=None):
    """shrink one line from size to min_size; still too wide -> ellipsis. width(text, font) measures (default: advance)."""
    width = width or (lambda s, f: f.getlength(s)); s = size
    while True:
        f = font_for(kind, s, text)
        if width(text, f) <= max_w or s <= min_size: break
        s = max(min_size, int(s * 0.93))
    return f, ellipsize(text, lambda x: width(x, f), max_w)

def fit_block(text, kind, size, min_size, max_w):
    """one line shrunk to min_size; else two word-wrapped lines (shrunk again); else ellipsis per line. -> (font, lines)"""
    s = size
    while True:
        f = font_for(kind, s, text)
        if f.getlength(text) <= max_w: return f, [text]
        if s <= min_size: break
        s = max(min_size, int(s * 0.93))
    words = text.split()
    if len(words) < 2: return f, [ellipsize(text, f.getlength, max_w)]
    f0 = font_for(kind, size, text)
    best = min(((" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))), key=lambda ab: max(f0.getlength(ab[0]), f0.getlength(ab[1])))
    s = size
    while True:
        f = font_for(kind, s, text)
        if max(f.getlength(l) for l in best) <= max_w: return f, list(best)
        if s <= min_size:   # too long even for two lines: fill line 1 greedily, end line 2 with an ellipsis
            k = 1
            while k < len(words) and f.getlength(" ".join(words[:k + 1])) <= max_w: k += 1
            return f, [ellipsize(" ".join(words[:k]), f.getlength, max_w), ellipsize(" ".join(words[k:]), f.getlength, max_w)]
        s = max(min_size, int(s * 0.93))

def lines_img(f, lines, fill, lead=1.06, **kw):
    """stack centred text_img lines on a shared baseline grid."""
    ims = [fx.text_img(l, f, fill, **kw) for l in lines]
    if len(ims) == 1: return ims[0]
    pitch = int(f.size * lead); tops = [i * pitch + f.getbbox(l)[1] for i, l in enumerate(lines)]
    out = Image.new("RGBA", (max(i.width for i in ims), max(t + i.height for t, i in zip(tops, ims))), (0, 0, 0, 0))
    for t, im in zip(tops, ims): out.alpha_composite(im, ((out.width - im.width) // 2, t))
    return out

def tracked_w(text, f, track):
    sp = int(f.size * track); return sum(f.getlength(ch) if ch != " " else f.size // 3 for ch in text) + sp * max(len(text) - 1, 0)

def tracked(text, f, fill, track):
    sp = int(f.size * track); ws = [f.getlength(ch) if ch != " " else f.size // 3 for ch in text]
    bb = f.getbbox(text); pad = 16; im = Image.new("RGBA", (int(sum(ws) + sp * (len(text) - 1)) + 2 * pad, bb[3] - bb[1] + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im); x = pad
    for ch, w_ in zip(text, ws):
        if ch != " ": d.text((x, pad - bb[1]), ch, font=f, fill=fill + (255,))
        x += w_ + sp
    return im

def pill(text, f, fg, bg, pad, alpha=1.0, track=0.0):
    t = tracked(text, f, fg, track) if track else fx.text_img(text, f, fg)
    w, h = t.width + 2 * pad[0] - 20, f.getbbox("Hg")[3] + 2 * pad[1]
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), h // 2, fill=bg + (int(255 * alpha),))
    im.alpha_composite(t, (int((w - t.width) / 2), int((h - t.height) / 2) + 2)); return im

# ---------------------------------------------------------------- image helpers
class Reader:
    """Sequential cover-cropped frames from ss; holds the last frame when the clip ends. A start at/after the end
    falls back to the clip's last moment (same as the preview's grab)."""
    def __init__(self, c, w, h):
        self.c, self.w, self.h = c, w, h; self.dur = fx.duration(c["src"]); ss = c["ss"]
        if ss > self.dur - 0.1:
            ss = max(0.0, self.dur - 0.1); print(f'note: start {c["ss"]:.1f}s is past the end of {os.path.basename(c["src"])} ({self.dur:.1f}s) -> holding its last frame')
        cx, cy = c.get("cx", 0.5), c.get("cy", 0.5)
        vf = f"fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-{w})*{cx}:(ih-{h})*{cy}"
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{ss:.3f}", "-i", c["src"], "-vf", vf, "-an", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.last = None
    def next(self):
        b = self.p.stdout.read(self.w * self.h * 3)
        if len(b) == self.w * self.h * 3: self.last = np.frombuffer(b, np.uint8).reshape(self.h, self.w, 3)
        if self.last is None: self.last = grab(dict(self.c, ss=0), max(0.0, self.dur - 0.5), self.w, self.h)
        return self.last
    def close(self): self.p.kill()

def grab(c, t, w, h):
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-{w})*{c.get('cx', 0.5)}:(ih-{h})*{c.get('cy', 0.5)}"
    for k in range(2):   # past the end -> last frame (same as Reader)
        tt = c.get("ss", 0) + t if k == 0 else max(0, fx.duration(c["src"]) - 0.1)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{tt:.3f}", "-i", c["src"], "-frames:v", "1", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                             capture_output=True).stdout
        if len(raw) >= w * h * 3: return np.frombuffer(raw[:w * h * 3], np.uint8).reshape(h, w, 3)
    raise SystemExit("cannot read " + c["src"])

_g = st["grade"]
LUT = np.clip((np.arange(256, dtype=np.float32) - 128) * _g["contrast"] + 128 + _g["lift"], 0, 255).astype(np.uint8)
SATM = (np.eye(3) * _g["sat"] + (1 - _g["sat"]) / 3).astype(np.float32)
def grade(img):   # uint8 -> uint8: contrast/lift LUT + saturation matrix
    x = cv2.LUT(img, LUT)
    return cv2.transform(x, SATM) if abs(_g["sat"] - 1) > 0.01 else x

def rgba(im):   # PIL RGBA -> (bgr float, alpha float)
    a = np.asarray(im).astype(np.float32); return a[..., 2::-1].copy(), a[..., 3:4] / 255

def blit(canvas, patch, cx, cy, a=1.0, sc=1.0):
    """alpha-blend a (bgr, alpha) patch centred at cx, cy onto a canvas (float32, or uint8: only the patch region is
    converted to float)."""
    if a <= 0.01: return
    col, al = patch
    if abs(sc - 1) > 0.01:
        sz = (max(1, int(col.shape[1] * sc)), max(1, int(col.shape[0] * sc)))
        col = cv2.resize(col, sz, interpolation=cv2.INTER_LINEAR); al = cv2.resize(al, sz, interpolation=cv2.INTER_LINEAR)
        if al.ndim == 2: al = al[..., None]
    h, w = al.shape[:2]; x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    X0, Y0, X1, Y1 = max(x0, 0), max(y0, 0), min(x0 + w, canvas.shape[1]), min(y0 + h, canvas.shape[0])
    if X1 <= X0 or Y1 <= Y0: return
    al = al[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0] * a; col = col[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
    if canvas.dtype == np.uint8:
        reg = canvas[Y0:Y1, X0:X1].astype(np.float32); reg *= 1 - al; reg += col * al
        canvas[Y0:Y1, X0:X1] = np.clip(reg, 0, 255).astype(np.uint8)
    else:
        reg = canvas[Y0:Y1, X0:X1]; reg *= 1 - al; reg += col * al

def round_mask(w, h, r, ss=4):
    m = np.zeros((h * ss, w * ss), np.uint8); R = r * ss
    cv2.rectangle(m, (R, 0), (w * ss - R - 1, h * ss - 1), 255, -1); cv2.rectangle(m, (0, R), (w * ss - 1, h * ss - R - 1), 255, -1)
    for cx, cy in ((R, R), (w * ss - R - 1, R), (R, h * ss - R - 1), (w * ss - R - 1, h * ss - R - 1)): cv2.circle(m, (cx, cy), R, 255, -1)
    return cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)[..., None] / 255

def paper(tone):
    """procedural paper: base tone + soft blotches + fine grain + slight vignette (static)."""
    rng = np.random.default_rng(7); base = np.ones((H, W, 3), np.float32) * bgr(tone["bg"])
    lo = cv2.resize(rng.normal(0, 1, (H // 48, W // 48)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    lo = cv2.GaussianBlur(lo, (0, 0), 40); lo /= np.abs(lo).max() + 1e-6
    fine = rng.normal(0, 1, (H, W)).astype(np.float32); fine = cv2.GaussianBlur(fine, (0, 0), 0.7)
    fib = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), sigmaX=6, sigmaY=0.8)   # faint horizontal fibres
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); vig = ((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2
    d = lo * tone["blotch"] + fine * tone["noise"] + fib * tone["noise"] * 1.5 - vig * tone["vignette"]
    return np.clip(base + d[..., None], 0, 255)

# ---------------------------------------------------------------- audio
def has_sound(path, ss, t):
    try: x = fx.load_audio(path, ss, t)
    except Exception: return None
    return x if len(x) > fx.SR * 0.2 and np.abs(x).max() > 1e-4 else None

def finish_audio(tmp, out, sfx, segments):
    """segments: list of (array, t, db, normalize) beds. With a bed -> fx.Mix + loudnorm. No bed -> SFX at fixed level
    (no loudness boost) or a silent track, so silence never reaches loudnorm."""
    mix = fx.Mix(DUR); bed = False
    if song:
        mix.music(song["path"], song.get("start", 0), song.get("db", 0) if song.get("db", 0) > -6 else 0, 0.05, 1.0); bed = True
    for arr, t, db, nz in segments: mix.add(arr, t, db, nz); bed = True
    for name, t in sfx:
        p = P(st["sfx"][name])
        if os.path.exists(p) and 0 <= t < DUR: mix.add(fx.load_audio(p), t, st["sfx_db"])
    if bed and np.abs(mix.m).max() > 1e-4: mix.mux(tmp, out, st["lufs"]); return
    m = mix.m[:int(DUR * fx.SR)]
    if np.abs(m).max() > 1e-4:   # SFX only: keep them as they are (peak about -12 dBFS), no loudness push
        raw = out.replace(".mp4", "_mix.f32"); m.astype(np.float32).tofile(raw); src = ["-f", "f32le", "-ar", str(fx.SR), "-ac", "2", "-i", raw]
    else: raw = None; src = ["-f", "lavfi", "-t", f"{DUR:.3f}", "-i", f"anullsrc=r={fx.SR}:cl=stereo"]
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y"] + src + ["-i", tmp, "-map", "1:v", "-map", "0:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-shortest", "-movflags", "+faststart", out], check=True)
    finally:
        if raw and os.path.exists(raw): os.remove(raw)
    os.remove(tmp); print("note: no song and no clip audio -> " + ("SFX only, not loudness-normalised" if raw else "silent audio track"))

# ================================================================ SIDE mode
def side_setup():
    s = st["side"]; S = {"s": s}
    pw, ph, r, b = s["panel_w"], s["panel_h"], s["radius"], s["border"]
    S["mask"] = round_mask(pw, ph, r)
    outer = round_mask(pw + 2 * b, ph + 2 * b, r + b); inner = np.zeros_like(outer); inner[b:-b, b:-b] = S["mask"]
    S["ring"] = np.clip(outer - inner, 0, 1)
    pad = s["shadow_blur"] * 2; sh = np.zeros((ph + 2 * pad, pw + 2 * pad), np.float32); sh[pad:-pad, pad:-pad] = S["mask"][..., 0]
    S["shadow"] = cv2.GaussianBlur(sh, (0, 0), s["shadow_blur"] / 2)[..., None] * TONE["shadow"]
    gp = s["glow_px"] * 3; gl = np.zeros((ph + 2 * b + 2 * gp, pw + 2 * b + 2 * gp), np.float32); gl[gp:-gp, gp:-gp] = S["ring"][..., 0]
    gl = cv2.dilate(gl, np.ones((5, 5), np.uint8)); S["glow"] = np.clip(cv2.GaussianBlur(gl, (0, 0), s["glow_px"]) * s["glow_gain"], 0, 1)[..., None]
    S["bg"] = paper(TONE); big = (int(ph * 1.2) + 4 * s["shadow_blur"], int(pw * 1.2) + 4 * s["shadow_blur"], 3)
    S["black"] = np.zeros(big, np.float32); S["acc_full"] = np.ones(big, np.float32) * bgr(ACC); S["plain_full"] = np.ones(big, np.float32) * bgr(TONE["border"])
    S["glow_col"] = (np.ones(S["glow"].shape[:2] + (3,), np.float32) * bgr(ACC), S["glow"])
    ink, muted = tuple(TONE["ink"]), tuple(TONE["muted"])
    cta = (plan.get("cta") or "").strip()
    gx = (W - 2 * pw - s["gap"]) / 2; S["cx"] = [gx + pw / 2, gx + pw * 1.5 + s["gap"]]; S["cy"] = s["panel_y"] + (0 if cta else s["no_cta_dy"])
    # labels: shrink to label_min, then ellipsis; never wider than the panel
    la, lb = (plan.get("label_a") or "").strip(), (plan.get("label_b") or "").strip(); lw = pw - s["label_side_pad"]
    def label(text, kind, size, fill):
        f, t = fit_line(text, kind, size, s["label_min"], lw); return rgba(fx.text_img(t, f, fill))
    S["la"] = label(la, "sans", s["label_a_size"], muted) if la else None
    S["lb"] = label(lb, "bold", s["label_b_size"], ACC) if lb else None
    # CTA pill: text fits inside cta_max_w of the frame minus the pill padding
    if cta:
        fg, bg = ((255, 255, 255), ink) if LIGHT else ((20, 20, 22), (244, 242, 236))
        f, t = fit_line(cta, "bold", s["cta_size"], s["cta_min"], W * s["cta_max_w"] - 2 * s["cta_pad"][0])
        S["cta"] = rgba(pill(t, f, fg, bg, s["cta_pad"]))
    else: S["cta"] = None
    # header: each line shrinks to header_min x size, then wraps onto two lines, then ellipsis
    hdr = [(h or "").strip() for h in (list(plan.get("header") or []) + ["", ""])[:2]]; mw = W * s["header_max_w"]
    def head(text, kind, size, fill):
        f, lines = fit_block(text, kind, size, int(size * s["header_min"]), mw); return rgba(lines_img(f, lines, fill))
    S["h1"] = head(hdr[0], "bold", s["header1_size"], ink) if hdr[0] else None
    S["h2"] = head(hdr[1], "serif_italic", s["header2_size"], ACC if plan.get("header2_accent") else ink) if hdr[1] else None
    # vertical header layout from the real heights; squeeze uniformly if the block would reach the labels
    lab_h = max([x[1].shape[0] for x in (S["la"], S["lb"]) if x] + [0])
    bottom = S["cy"] - ph / 2 - s["label_gap"] - lab_h - s["header_clear"]; top = s["header_top"]
    hs = [x for x in (S["h1"], S["h2"]) if x]; gap = s["header_gap"] if len(hs) == 2 else 0
    tot = sum(x[1].shape[0] for x in hs) + gap
    if tot > bottom - top:
        k = (bottom - top - gap) / (tot - gap)
        rs = lambda x: (cv2.resize(x[0], None, fx=k, fy=k, interpolation=cv2.INTER_AREA), cv2.resize(x[1], None, fx=k, fy=k, interpolation=cv2.INTER_AREA)[..., None])
        S["h1"] = rs(S["h1"]) if S["h1"] else None; S["h2"] = rs(S["h2"]) if S["h2"] else None
        tot = sum(x[1].shape[0] for x in (S["h1"], S["h2"]) if x) + gap
    yc = min(max(s["header_y"], top + tot / 2), bottom - tot / 2)
    h1h = S["h1"][1].shape[0] if S["h1"] else 0; h2h = S["h2"][1].shape[0] if S["h2"] else 0
    S["h1y"] = yc - tot / 2 + h1h / 2; S["h2y"] = yc + tot / 2 - h2h / 2
    S["t_in"] = [s["first_at"], s["first_at"] + s["stagger"]]
    S["hl_at"] = snap(float(plan["highlight_at"])) if plan.get("highlight_at") not in (None, "", False) else None
    S["cta_at"] = float(plan.get("cta_at", max(1.5, DUR - 3.5)))
    S["hdr_end"] = s["header_in_s"] + s["header_stagger"]
    return S

def side_state(S, t, k):
    """position / alpha / scale / glow of panel k at time t."""
    s = S["s"]; p = fx.clamp01((t - S["t_in"][k]) / s["slide_s"]); pp = fx.back_out(p, 1.2) if p < 1 else 1.0
    al = fx.ease_out(p * 1.6); cy = S["cy"] + (1 - pp) * s["slide_from"]; sc, glow = 1.0, 0.0
    if k == 1 and S["hl_at"] is not None:
        q = (t - S["hl_at"]) / s["pulse_s"]
        if 0 <= q <= 1: sc = 1 + s["pulse_scale"] * math.sin(math.pi * q)
        if q >= 0: glow = 1.0 - 0.45 * fx.ease_io((q - 0.6) / 0.7)   # flare, then the accent border stays
    return p, al, cy, sc, glow

def side_settled(S, t):
    s = S["s"]; lab_end = S["t_in"][1] + s["label_delay"] + s["label_in_s"]
    tt = [S["t_in"][1] + s["slide_s"], lab_end, S["hdr_end"]]
    if S["hl_at"] is not None and t >= S["hl_at"]: tt.append(S["hl_at"] + 1.3 * s["pulse_s"])
    if S["cta"] and t >= S["cta_at"]: tt.append(S["cta_at"] + s["cta_pop_s"])
    ok = t >= max(tt) and not (S["hl_at"] is not None and S["hl_at"] - 0.05 <= t < S["hl_at"] + 1.3 * s["pulse_s"]) \
         and not (S["cta"] and S["cta_at"] - 0.05 <= t < S["cta_at"] + s["cta_pop_s"])
    return ok, (S["hl_at"] is not None and t >= S["hl_at"], bool(S["cta"]) and t >= S["cta_at"])

def side_base(S, t):
    """paper + header + shadows + glow + labels + CTA (everything except the playing video and its border), uint8."""
    s = S["s"]; can = S["bg"].copy(); ph = s["panel_h"]
    p1 = fx.ease_out(t / s["header_in_s"]); p2 = fx.ease_out((t - s["header_stagger"]) / s["header_in_s"])
    if S["h1"]: blit(can, S["h1"], W / 2, S["h1y"] + (1 - p1) * s["header_drop"], p1)
    if S["h2"]: blit(can, S["h2"], W / 2, S["h2y"] + (1 - p2) * s["header_drop"], p2)
    for k in (0, 1):
        p, al, cy, sc, glow = side_state(S, t, k); cx = S["cx"][k]
        if p <= 0: continue
        shadow = S["shadow"] if abs(sc - 1) < 0.002 else cv2.resize(S["shadow"], None, fx=sc, fy=sc)[..., None]
        blit(can, (S["black"][:shadow.shape[0], :shadow.shape[1]], shadow), cx, cy + s["shadow_dy"] * sc, al)
        if glow > 0: blit(can, S["glow_col"], cx, cy, al * glow * 0.9, sc)
        lab = S["la"] if k == 0 else S["lb"]
        if lab:
            lp = fx.ease_out((t - S["t_in"][k] - s["label_delay"]) / s["label_in_s"])
            blit(can, lab, cx, S["cy"] - ph * sc / 2 - s["label_gap"] - lab[1].shape[0] / 2 + s["label_nudge"] + (1 - lp) * s["label_rise"], lp)
    if S["cta"] and t >= S["cta_at"]:
        q = (t - S["cta_at"]) / s["cta_pop_s"]; blit(can, S["cta"], W / 2, s["cta_y"], fx.ease_out(q * 2), 0.6 + 0.4 * fx.back_out(q, s["cta_back"]))
    return np.clip(can, 0, 255).astype(np.uint8)

def side_frame(S, t, fa, fb):
    ok, key = side_settled(S, t)
    if ok:
        if S.get("cache_key") != key: S["cache"], S["cache_key"] = side_base(S, t), key
        can = S["cache"].copy()
    else: can = side_base(S, t)
    for k, fr in enumerate((fa, fb)):
        p, al, cy, sc, glow = side_state(S, t, k); cx = S["cx"][k]
        if p <= 0: continue
        frame, mask, ring = grade(fr).astype(np.float32), S["mask"], S["ring"]
        if abs(sc - 1) > 0.002:
            frame = cv2.resize(frame, None, fx=sc, fy=sc); mask = cv2.resize(mask, None, fx=sc, fy=sc)[..., None]; ring = cv2.resize(ring, None, fx=sc, fy=sc)[..., None]
        blit(can, (frame, mask), cx, cy, al)
        col = S["acc_full"] if glow > 0 else S["plain_full"]
        blit(can, (col[:ring.shape[0], :ring.shape[1]], ring), cx, cy, al)
    return can

# ================================================================ REVEAL mode
def reveal_setup():
    r = st["reveal"]; S = {"r": r}
    S["sw"] = snap(float(plan.get("switch_at", DUR * 0.45)))
    S["trans"] = plan.get("transition", "wipe")
    if S["trans"] not in ("wipe", "flash"): raise SystemExit("transition must be wipe or flash")
    pw = W * r["label_max_w"] - 2 * r["pill_pad"][0]
    def lab(text):
        text = (text or "").strip()
        if not text: return None
        f, t = fit_line(text, "sans", r["label_size"], r["label_min"], pw, width=lambda x, f: tracked_w(x, f, r["label_track"]))
        return rgba(pill(t, f, (255, 255, 255), (0, 0, 0), r["pill_pad"], r["pill_alpha"], r["label_track"]))
    S["la"], S["lb"] = lab(plan.get("label_a")), lab(plan.get("label_b"))
    et = (plan.get("end_title") or "").strip()
    if et:
        f, lines = fit_block(et, "title_serif", r["end_size"], int(r["end_size"] * r["end_min"]), W * r["end_max_w"])
        S["end"] = rgba(lines_img(f, lines, (255, 255, 255), lead=1.08, shadow=(0, 0, 0), glow_px=r["end_glow"]))
    else: S["end"] = None
    S["end_at"] = DUR - r["end_s"] if et else None
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); S["diag"] = xx + yy * r["wipe_slope"]
    return S

def reveal_frame(S, t, fa, fb):
    r = S["r"]; sw = S["sw"]; ws = r["wipe_s"] if S["trans"] == "wipe" else 0
    z = lambda f, t0: fx.zoom(f, 1 + r["push"] * fx.clamp01((t - t0) / max(DUR - t0, 1)))
    if t < sw - ws / 2 or fb is None: can = grade(z(fa, 0))
    elif t >= sw + ws / 2 or S["trans"] == "flash": can = grade(z(fb, sw))
    else:   # diagonal soft wipe with a thin bright edge
        p = fx.ease_io((t - (sw - ws / 2)) / ws); ga, gb = grade(z(fa, 0)).astype(np.float32), grade(z(fb, sw)).astype(np.float32)
        edge = -300 + p * (W + H * r["wipe_slope"] + 600)
        d = S["diag"] - edge; m = np.clip(0.5 - d / r["wipe_soft"], 0, 1)[..., None]
        c = gb * m + ga * (1 - m); line = np.exp(-(d / r["wipe_edge_px"]) ** 2)[..., None] * r["wipe_edge_a"]; c = c * (1 - line) + 255 * line
        can = np.clip(c, 0, 255).astype(np.uint8)
    if S["trans"] == "flash" and abs(t - sw) < r["flash_s"]:
        a = (1 - abs(t - sw) / r["flash_s"]) ** 1.5 * (0.8 if t < sw else 1.0)
        if a > 0: can = cv2.addWeighted(can, 1 - a, np.full_like(can, 255), a, 0)
    ly = H * r["label_y"]; li, ld = r["label_in_s"], r["label_rise"]
    if S["la"]:
        a = fx.ease_out((t - 0.3) / li) * (1 - fx.clamp01((t - (sw - ws / 2 - 0.3)) / 0.25)); blit(can, S["la"], W / 2, ly + (1 - fx.ease_out((t - 0.3) / li)) * ld, a)
    if S["lb"]:
        t0 = sw + ws / 2 + 0.15; a = fx.ease_out((t - t0) / li)
        if S["end_at"] is not None: a *= 1 - fx.clamp01((t - S["end_at"]) / 0.3)
        blit(can, S["lb"], W / 2, ly + (1 - a) * ld, a)
    if S["end"] is not None and t >= S["end_at"]:
        q = (t - S["end_at"]) / r["end_in_s"]; can = cv2.convertScaleAbs(can, alpha=1 - r["end_dim"] * fx.ease_io(q))
        blit(can, S["end"], W / 2, H * 0.5 + (1 - fx.ease_out(q)) * r["end_rise"], fx.ease_out(q), 1.0 + r["end_grow"] * (t - S["end_at"]) / r["end_s"])
    return can

# ================================================================ render
SA = st["sfx_at"]
if MODE == "side":
    S = side_setup(); pw, ph = st["side"]["panel_w"], st["side"]["panel_h"]; draw = side_frame
    sizes = (pw, ph); b_from = 0.0
    sfx = [("whoosh", S["t_in"][0] + SA["whoosh"])] + ([("pop", S["hl_at"] + SA["pop"])] if S["hl_at"] is not None else []) + ([("click", S["cta_at"] + SA["click"])] if S["cta"] else [])
    shots = [0.55, 1.4, 3.0] + ([S["hl_at"] + 0.4] if S["hl_at"] is not None else []) + ([S["cta_at"] + 0.8] if S["cta"] else []) + [DUR - 0.4]
else:
    S = reveal_setup(); sizes = (W, H); draw = reveal_frame; b_from = S["sw"] - st["reveal"]["wipe_s"]
    sfx = [("whoosh" if S["trans"] == "wipe" else "flash", S["sw"] + SA["switch"])] + ([("pop", S["end_at"] + SA["end_pop"])] if S["end"] is not None else [])
    mid = S["sw"] if S["trans"] == "wipe" else S["sw"] + st["reveal"]["flash_s"] * 0.6   # a pure-white flash frame shows nothing
    shots = [1.0, S["sw"] - 0.6, mid, S["sw"] + 0.9] + ([S["end_at"] + 0.9] if S["end"] is not None else []) + [DUR - 0.3]
shots = sorted({round(min(max(x, 0), DUR - 1 / FPS), 2) for x in shots})

if PREVIEW:
    out = []
    for t in shots:
        fa = grab(A, t, *sizes); fb = grab(B, (t - b_from) if MODE == "reveal" else t, *sizes) if (MODE == "side" or t >= b_from) else None
        out.append(draw(S, t, fa, fb))
    fx.sheet(out, os.path.join(OUTD, "preview_sheet.jpg"), 4, [f"{t:.1f}s" for t in shots]); print("preview written", shots); sys.exit()

out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); tmp = os.path.join(OUTD, "_video_compare.mp4")
ra = Reader(A, *sizes); rb = Reader(B, *sizes) if MODE == "side" else None
enc = fx.Encoder(tmp, W, H, FPS); fb = None; done = False; FADE = st["fade_frames"] if plan.get("fade_out", True) else 0
try:
    for i in range(N):
        t = i / FPS
        if MODE == "reveal" and t >= b_from and rb is None: rb = Reader(B, *sizes)
        fa = ra.next() if (MODE == "side" or t < S["sw"] + 1) else ra.last
        fb = rb.next() if rb else None
        img = draw(S, t, fa, fb)
        if FADE and i >= N - FADE: img = cv2.convertScaleAbs(img, alpha=1 - (i - (N - FADE)) / FADE)
        enc.write(img)
        if i % 60 == 0: print(f"frame {i}/{N}")
    enc.close(); ra.close(); rb and rb.close()
    segs = []
    if not song and plan.get("clip_audio", True):
        if MODE == "side":
            x = has_sound(A["src"], A["ss"], DUR)
            if x is not None: segs.append((x, 0, 0, False))
        else:
            sw = S["sw"]; f = int(0.3 * fx.SR)
            xa = has_sound(A["src"], A["ss"], sw + 0.15); xb = has_sound(B["src"], B["ss"], DUR - b_from)
            if xa is not None and len(xa) > f: xa = xa.copy(); xa[-f:] *= np.linspace(1, 0, f)[:, None]; segs.append((xa, 0, 0, False))
            fi = int((sw - b_from + 0.15) * fx.SR)
            if xb is not None and len(xb) > fi: xb = xb.copy(); xb[:fi] *= np.linspace(0, 1, fi)[:, None]; segs.append((xb, b_from, 0, False))
    finish_audio(tmp, out, sfx, segs); done = True; print("wrote", out)
finally:
    if not done:
        try: enc.p.kill()
        except Exception: pass
        ra.close(); rb and rb.close()
        if os.path.exists(tmp): os.remove(tmp)
