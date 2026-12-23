"""Scrapbook vlog reel (9:16): the user's clips cut on music beats (or every N seconds) with a warm soft grade - full frame,
or fitted 16:9 as a bordered photo on a procedural paper background - plus cut-out photo "stickers" (the user's stills
with a white sticker border, drop shadow, slight rotation, optional tape, popping in with a bounce) placed around the
frame at set times, small handwritten captions per clip, an optional handwritten title and a date/place stamp
(rubber stamp or orange film-camera date). Music + optional clip sound, -14 LUFS.

Usage: python scripts/scrapbook.py PLAN.json [--preview] [--style style_x.json]   (renders go to out/ beside the plan, or $REEL_OUT)
PLAN: {"out", "footage_dir", "frame": "paper"|"full", "title": "",
       "clips": [{"src", "ss", "cx", "cy", "caption"}], "timing": "beats"|"seconds", "beats_per_clip": 4, "seconds_per_clip": 2.0,
       "seconds": max length, "music": {"path", "start", "db"}, "clip_audio": false,
       "stickers": [{"src", "t", "dur", "x", "y", "size", "rot", "tape"}],
       "stamp": {"place": "Lisbon", "date": "", "style": "rubber"|"film"}}"""
import json, os, re, sys, subprocess, math, time
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter, ImageOps
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

plan = json.load(open(sys.argv[1], encoding="utf-8")); PREVIEW = "--preview" in sys.argv
P = fx.resolver(sys.argv[1])
STYLE = sys.argv[sys.argv.index("--style") + 1] if "--style" in sys.argv[:-1] else plan.get("style", "style.json")
st = json.load(open(P(STYLE), encoding="utf-8"))
OUT = os.path.join(fx.out_dir(sys.argv[1]), plan["out"]); OUTD = os.path.dirname(OUT); os.makedirs(OUTD, exist_ok=True)   # an existing name becomes the next free _vN at the end
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"]); C = {k: tuple(v) for k, v in st["colors"].items()}
root = P(plan.get("footage_dir") or "")
SRC = lambda p: P(p if os.path.isabs(p) or not root else os.path.join(root, p))   # footage_dir + src, or src relative to the plan
MODE = plan.get("frame", "paper")
if MODE not in ("paper", "full"): raise SystemExit("frame must be paper or full")
G, PP, CP, SK, STP = st["grade"], st["paper"], st["caption"], st["sticker"], st["stamp"]
clips = plan.get("clips") or []
if not clips: raise SystemExit("plan has no clips")

# ---------------------------------------------------------------- timeline (beats or seconds)
_DUR = {}
def dur_of(p):
    if p not in _DUR:
        if not os.path.exists(p): raise SystemExit("clip not found: " + p)
        _DUR[p] = fx.duration(p)
    return _DUR[p]
MAXS = float(plan.get("seconds") or 0) or 60.0
mus = None
if plan.get("music"):
    m = plan["music"]; mus = P(m["path"]); m_start = float(m.get("start", 0))
    if not os.path.exists(mus): raise SystemExit("music not found: " + mus)
TIMING = plan.get("timing", "beats" if mus else "seconds")
if TIMING == "beats" and not mus: print("note: no music, so cutting every seconds_per_clip instead of on beats"); TIMING = "seconds"
if TIMING == "beats":
    bpc = max(1, int(plan.get("beats_per_clip", 4)))
    bt = fx.beats(mus, m_start, min(MAXS, len(clips) * bpc * 0.9) + 8)
    step = float(np.median(np.diff(bt))) if len(bt) > 2 else 0.5
    grid = ([bt[0] - step * k for k in range(int(bt[0] / step), 0, -1)] + bt) if bt else [0.0]
    if grid[0] > 1e-3: grid = [0.0] + grid
    def beat_time(i): return grid[i] if i < len(grid) else grid[-1] + (i - len(grid) + 1) * step
    CUTS = [beat_time(i * bpc) for i in range(len(clips) + 1)]
    CUTS[0] = 0.0
    print(f"beat {step:.3f}s, {bpc} beats per clip")
else:
    spc = max(0.4, float(plan.get("seconds_per_clip", 2.0)))
    CUTS = [i * spc for i in range(len(clips) + 1)]
END = min(CUTS[-1], MAXS); CUTS = [c for c in CUTS if c < END - 0.25] + [END]   # never add the end cut twice
if len(CUTS) < 2: raise SystemExit("length too short for one clip")
DUR = CUTS[-1]; N = int(round(DUR * FPS)); NSEG = len(CUTS) - 1
if NSEG < len(clips): print(f"note: only the first {NSEG} of {len(clips)} clips fit in {DUR:.1f}s")

# ---------------------------------------------------------------- layout
if MODE == "paper":
    WW = PP["window_w"] // 2 * 2; WH = int(round(WW / float(plan.get("window_aspect", PP["window_aspect"])))) // 2 * 2
    WH = min(WH, int(H * 0.62) // 2 * 2)
    WX0 = (W - WW) // 2; WY0 = int(H * PP["window_y"] - WH / 2)
else: WW, WH, WX0, WY0 = W, H, 0, 0

def paper_bg():
    rng = np.random.default_rng(11); base = np.zeros((H, W, 3), np.float32); base[:] = np.float32(C["paper"][::-1])
    low = cv2.resize(rng.normal(0, 1, (H // 60, W // 60)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    mid = cv2.GaussianBlur(rng.normal(0, 1, (H // 4, W // 4)).astype(np.float32), (0, 0), 1.5); mid = cv2.resize(mid, (W, H))
    base += (low * PP["noise"] + mid * PP["noise"] * 0.5)[..., None]
    base += rng.normal(0, PP["grain"], (H, W)).astype(np.float32)[..., None]
    im = Image.fromarray(np.clip(base[..., ::-1], 0, 255).astype(np.uint8)).convert("RGBA")
    fib = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(fib)
    for _ in range(PP["fibers"]):   # short curly paper fibres
        x, y = rng.uniform(0, W), rng.uniform(0, H); a = rng.uniform(0, math.pi); L = rng.uniform(8, 34); pts = []
        for k in range(6):
            a += rng.normal(0, 0.35); x += math.cos(a) * L / 6; y += math.sin(a) * L / 6; pts.append((x, y))
        col = C["fiber"] if rng.random() < 0.6 else C["white"]; d.line(pts, fill=col + (int(rng.uniform(25, 70)),), width=1)
    im.alpha_composite(fib)
    out = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2BGR).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vg = 1 - PP["vignette"] * (((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2) * 2.2
    return np.clip(out * vg[..., None], 0, 255).astype(np.uint8)

# ---------------------------------------------------------------- warm soft grade
def _grade_matrix():
    s, c, g, l = G["sat"], G["contrast"], G["gain"], G["lift"]; tint = np.float32(G["tint"])[::-1] / 255
    D = np.full((3, 3), (1 - s) / 3, np.float32) + np.eye(3, dtype=np.float32) * s
    M = (D * c * g) * tint[:, None]; off = ((128 - 128 * c) * g + l) * tint
    return np.hstack([M, off[:, None]]).astype(np.float32)
GM = _grade_matrix()
_yy, _xx = np.mgrid[0:WH, 0:WW].astype(np.float32)
VIG = np.repeat(np.clip(1 - G["vignette"] * (((_xx - WW / 2) / WW) ** 2 + ((_yy - WH / 2) / WH) ** 2) * 2.4, 0, 1)[..., None], 3, 2).astype(np.float32)
del _yy, _xx
_r = np.random.default_rng(5); GRAIN = []
for _ in range(4):
    n = cv2.resize(_r.normal(0, G["grain"], (WH // 2, WW // 2)).astype(np.float32), (WW, WH))
    GRAIN.append((np.repeat(np.clip(n, 0, 255).astype(np.uint8)[..., None], 3, 2), np.repeat(np.clip(-n, 0, 255).astype(np.uint8)[..., None], 3, 2)))
def grade(img, i):
    x = cv2.transform(img, GM)
    if G["glow"] > 0:   # soft bloom: screen-blend a blurred copy
        b = cv2.GaussianBlur(cv2.resize(x, (WW // 4, WH // 4), interpolation=cv2.INTER_AREA), (0, 0), G["glow_sigma"] / 4)
        b = cv2.resize(b, (WW, WH), interpolation=cv2.INTER_LINEAR)
        x = cv2.addWeighted(x, 1.0, cv2.multiply(cv2.subtract(np.full_like(x, 255), x), b, scale=1 / 255), G["glow"], 0)
    x = cv2.multiply(x, VIG, dtype=cv2.CV_8U)
    if G["grain"]: gp, gn = GRAIN[i % len(GRAIN)]; x = cv2.subtract(cv2.add(x, gp), gn)
    return x

# ---------------------------------------------------------------- text helpers
NOTDEF = {}
def drawable(text, kind):
    f = F(kind, 80)
    if kind not in NOTDEF: nd = f.getmask("\ue000"); NOTDEF[kind] = (nd.size, bytes(nd))
    keep, drop = [], []
    for ch in text:
        if not ch.isspace():
            mk = f.getmask(ch)
            if (mk.size, bytes(mk)) == NOTDEF[kind]: drop.append(ch); continue
        keep.append(ch)
    if drop: print(f"warning: the {kind} font has no glyph for {''.join(sorted(set(drop)))!r}; left out")
    return re.sub(r"\s+", " ", "".join(keep)).strip()

def wrap(text, f, maxw):
    lines, cur = [], ""
    for w_ in text.split():
        t = (cur + " " + w_) if cur else w_
        if cur and f.getlength(t) > maxw: lines.append(cur); cur = w_
        else: cur = t
    return lines + ([cur] if cur else [])

def fit_text(text, kind, size, mn, maxw, max_lines=2):
    """one line shrinking to 80%, then up to max_lines lines shrinking to mn, then an ellipsis"""
    for s in range(size, max(mn, int(size * 0.8)) - 1, -2):
        f = F(kind, s)
        if f.getlength(text) <= maxw: return f, [text]
    for s in range(size, mn - 1, -2):
        f = F(kind, s); ls = wrap(text, f, maxw)
        if len(ls) <= max_lines and all(f.getlength(l) <= maxw for l in ls): return f, ls
    f = F(kind, mn); ls = wrap(text, f, maxw)[:max_lines]; l = ls[-1]
    while l and f.getlength(l + "…") > maxw: l = l[:-1]
    ls[-1] = l.rstrip() + "…"; print(f"warning: text too long, cut with an ellipsis: {text[:40]!r}")
    return f, ls

def text_img(text, kind, size, mn, maxw, col, shadow=False, max_lines=2):
    text = drawable(text, kind)
    if not text: return None
    f, ls = fit_text(text, kind, size, mn, maxw, max_lines); step = int(f.size * 1.12); a, d = f.getmetrics(); pad = 24
    w = int(max(f.getlength(l) for l in ls)) + 2 * pad; h = step * (len(ls) - 1) + a + d + 2 * pad
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
        for i, l in enumerate(ls): ds.text((w / 2 + 2, pad + i * step + 4), l, font=f, fill=(0, 0, 0, 170), anchor="ma", stroke_width=2, stroke_fill=(0, 0, 0, 170))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
    dr = ImageDraw.Draw(im)
    for i, l in enumerate(ls): dr.text((w / 2, pad + i * step), l, font=f, fill=col + (255,), anchor="ma")
    return im.crop(im.getbbox() or (0, 0, 1, 1))

# ---------------------------------------------------------------- stickers
def load_still(p):
    try: im = ImageOps.exif_transpose(Image.open(p)); im.load()
    except Exception as e: raise SystemExit(f"could not read sticker image {p}: {e}")
    return im.convert("RGBA")

def sticker_img(src, size, tape):
    im = load_still(src); sc = size / max(im.size); im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.LANCZOS)
    a = np.asarray(im.getchannel("A"))
    if (a > 250).all():   # plain photo: rounded-corner rectangle
        m = Image.new("L", (im.width * 3, im.height * 3), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width * 3 - 1, im.height * 3 - 1], SK["radius"] * 3, fill=255)
        im.putalpha(m.resize(im.size, Image.LANCZOS))
    b = SK["border"]; pad = b + SK["shadow_blur"] * 2 + max(SK["shadow_dx"], SK["shadow_dy"]) + 4
    w, h = im.width + 2 * pad, im.height + 2 * pad
    al = np.zeros((h, w), np.uint8); al[pad:pad + im.height, pad:pad + im.width] = np.asarray(im.getchannel("A"))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * b + 1, 2 * b + 1)); outline = cv2.dilate((al > 40).astype(np.uint8) * 255, k)
    outline = cv2.GaussianBlur(outline, (3, 3), 0)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sh = Image.new("RGBA", (w, h), C["shadow"] + (0,)); sm = np.zeros_like(outline)
    dx, dy = SK["shadow_dx"], SK["shadow_dy"]; sm[dy:, dx:] = outline[:h - dy, :w - dx]
    sh.putalpha(Image.fromarray(sm).filter(ImageFilter.GaussianBlur(SK["shadow_blur"])).point(lambda v: v * SK["shadow_alpha"] // 255)); out.alpha_composite(sh)
    wh = Image.new("RGBA", (w, h), C["border"] + (255,)); wh.putalpha(Image.fromarray(outline)); out.alpha_composite(wh)
    out.alpha_composite(im, (pad, pad))
    if tape:   # translucent masking-tape strip across the top edge, slightly torn ends
        tw, th = SK["tape_w"], SK["tape_h"]; t = Image.new("RGBA", (tw, th), (0, 0, 0, 0)); td = ImageDraw.Draw(t)
        rng = np.random.default_rng(hash(src) % 997); zig = lambda x0, s: [(x0 + s * rng.uniform(0, 7), y) for y in np.linspace(0, th, 7)]
        td.polygon(zig(0, 1) + zig(tw - 1, -1)[::-1], fill=C["tape"] + (SK["tape_alpha"],))
        t = t.rotate(rng.uniform(-8, 8), resample=Image.BICUBIC, expand=True); out.alpha_composite(t, ((w - t.width) // 2, max(0, pad - t.height // 2)))
    return out

slots = SK["slots_" + MODE]; STICK = []
for i, s in enumerate(plan.get("stickers") or []):
    t0 = float(s.get("t", 0.5 + i * 1.5))
    if t0 >= DUR: print(f"warning: sticker {os.path.basename(s['src'])} at {t0:.1f}s is after the end ({DUR:.1f}s); skipped"); continue
    sl = slots[i % len(slots)]; t1 = t0 + float(s["dur"]) if s.get("dur") else DUR + 1
    img = sticker_img(SRC(s["src"]), int(s.get("size", SK["size"])), s.get("tape", SK["tape"]))
    STICK.append({"img": img, "t0": t0, "t1": t1, "x": float(s.get("x", sl[0])) * W, "y": float(s.get("y", sl[1])) * H, "rot": float(s.get("rot", sl[2]))})

# ---------------------------------------------------------------- captions, title, stamp
CC = CP[MODE]
CAPS = []
for i in range(NSEG):
    c = clips[i].get("caption") or ""
    CAPS.append(text_img(c, CC["font"], CC["size"], CC["min"], CC["w"], C[CC["color"]], CC["shadow"]) if c.strip() else None)
CAP_X = W * CC["x"]; CAP_Y = (WY0 + WH + CC["y_gap"]) if MODE == "paper" else H * CC["y"]
TT = st["title"]
TITLE = text_img(plan["title"], TT["font"], TT["size"], TT["min"], TT["w"], C[TT["color_" + MODE]], MODE == "full") if (plan.get("title") or "").strip() else None

def rubber_stamp(lines):
    R = STP["rubber"]; f = F("stamp", R["size"]); fs = F("stamp", int(R["size"] * 0.62))
    ims = [(l, f if k == 0 else fs) for k, l in enumerate(lines)]
    tw = max(int(ff.getlength(l) + len(l) * ff.size * 0.12) for l, ff in ims); lh = [ff.getbbox("H")[3] - ff.getbbox("H")[1] for _, ff in ims]
    w = tw + 2 * R["pad_x"] + 2 * R["line"]; h = sum(lh) + R["gap"] * 2 * (len(ims) - 1) + 2 * R["pad_y"] + 2 * R["line"]
    S = 3; im = Image.new("L", (w * S, h * S), 0); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * S - 1, h * S - 1], 14 * S, outline=255, width=R["line"] * S)
    d.rounded_rectangle([(R["line"] + 5) * S, (R["line"] + 5) * S, (w - R["line"] - 6) * S, (h - R["line"] - 6) * S], 10 * S, outline=255, width=max(1, R["line"] // 2) * S)
    y = R["pad_y"] + R["line"]
    for (l, ff), hh in zip(ims, lh):
        big = F("stamp", ff.size * S); sp = big.size * 0.12; lw = sum(big.getlength(ch) for ch in l) + sp * (len(l) - 1); x = (w * S - lw) / 2
        for ch in l: d.text((x, y * S - big.getbbox("H")[1]), ch, font=big, fill=255); x += big.getlength(ch) + sp
        y += hh + R["gap"] * 2
    im = im.resize((w, h), Image.LANCZOS)
    rng = np.random.default_rng(3); n = cv2.GaussianBlur(rng.uniform(0, 1, (h, w)).astype(np.float32), (0, 0), 1.2)
    a = np.asarray(im, np.float32) * np.clip(0.55 + n * 0.9, 0, 1) * R["alpha"]       # uneven ink
    out = Image.new("RGBA", (w, h), C["rubber"] + (0,)); out.putalpha(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))
    return out.rotate(R["rot"], resample=Image.BICUBIC, expand=True)

def film_stamp(text):
    R = STP["film"]; f = F("film", R["size"]); bb = f.getbbox(text); pad = R["glow"] * 3
    im = Image.new("RGBA", (bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad), (0, 0, 0, 0)); pos = (pad - bb[0], pad - bb[1])
    g = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(g).text(pos, text, font=f, fill=C["film"] + (200,))
    im.alpha_composite(g.filter(ImageFilter.GaussianBlur(R["glow"]))); ImageDraw.Draw(im).text(pos, text, font=f, fill=C["film"] + (255,))
    return im

STAMP = None; sp_ = plan.get("stamp") or {}
place, date = (sp_.get("place") or "").strip(), (sp_.get("date") or "").strip()
if place or date:
    style = sp_.get("style") or ("rubber" if MODE == "paper" else "film")
    if style == "rubber":
        STAMP = rubber_stamp([x for x in (drawable(place.upper(), "stamp"), drawable(date.upper(), "stamp")) if x])
        R = STP["rubber"]; STAMP_XY = (float(sp_.get("x", R["x"])) * W, float(sp_.get("y", R["y"])) * H)
    else:
        STAMP = film_stamp(drawable("  ".join(x for x in (place.upper(), date) if x), "film"))
        R = STP["film"]; STAMP_XY = (float(sp_.get("x", R["x"])) * W - STAMP.width / 2, float(sp_.get("y", R["y"])) * H)
    if STAMP.width > W * 0.9: print("warning: stamp text is very long; keep place + date short")
STAMP_T = float(sp_.get("t", STP["delay_s"]))

# ---------------------------------------------------------------- overlay
def seg_of(t): return max(i for i in range(NSEG) if CUTS[i] <= t + 1e-6) if t < DUR else NSEG - 1

def overlay(t, under):
    """under=True: things drawn under the clip window (none yet); False: everything on top"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if TITLE is not None:
        p = fx.ease_out(t / 0.5); fx.paste(lay, TITLE, W / 2, H * TT["y"] + (1 - p) * 20, 1, TT["rot"], p)
    si = seg_of(t); cap = CAPS[si]
    if cap is not None:
        lt = t - CUTS[si] - CP["delay_s"]
        if lt > 0:
            p = fx.ease_out(lt / CP["fade_s"]); end = CUTS[si + 1] - t
            a = p * (fx.clamp01(end / 0.12) if si < NSEG - 1 else 1)
            fx.paste(lay, cap, CAP_X, CAP_Y + cap.height / 2 + (1 - p) * CP["rise_px"], 1, CC["rot"], a)
    if STAMP is not None and t >= STAMP_T:
        p = fx.clamp01((t - STAMP_T) / STP["pop_s"]); sc = 1.35 - 0.35 * fx.ease_out(p)    # stamped down
        fx.paste(lay, STAMP, STAMP_XY[0], STAMP_XY[1], sc, 0, fx.clamp01(p * 2))
    for s in STICK:
        if not s["t0"] <= t < s["t1"]: continue
        p = fx.clamp01((t - s["t0"]) / SK["pop_s"]); sc = max(0.02, fx.back_out(p, SK["back"]))
        rot = s["rot"] + (1 - fx.ease_out(p)) * SK["spin"]
        if s["t1"] <= DUR and t > s["t1"] - SK["out_s"]: sc *= fx.clamp01((s["t1"] - t) / SK["out_s"])
        fx.paste(lay, s["img"], s["x"], s["y"], sc, rot, fx.clamp01(p * 4))
    return lay

def ov_key(t):
    if t < 0.55: return None
    si = seg_of(t)
    if t - CUTS[si] < CP["delay_s"] + CP["fade_s"] + 0.03 or (si < NSEG - 1 and CUTS[si + 1] - t < 0.14): return None
    if STAMP is not None and STAMP_T - 0.01 <= t <= STAMP_T + STP["pop_s"] + 0.03: return None
    vis = []
    for k, s in enumerate(STICK):
        if s["t0"] - 0.01 <= t <= s["t0"] + SK["pop_s"] + 0.03 or (s["t1"] <= DUR and s["t1"] - SK["out_s"] - 0.01 <= t <= s["t1"]): return None
        if s["t0"] <= t < s["t1"]: vis.append(k)
    return (si, tuple(vis), STAMP is not None and t >= STAMP_T)
_OV = {}
def overlay_part(t):
    k = ov_key(t)
    if k is not None and k in _OV: return _OV[k]
    lay = overlay(t, False); bb = lay.getbbox(); part = None
    if bb:
        a = np.asarray(lay.crop(bb), np.float32); al = a[..., 3:4] / 255; part = (bb, 1 - al, a[..., 2::-1] * al)
    if k is not None: _OV[k] = part
    return part

# paper base with the photo window's white border + shadow baked in (the window itself is filled per frame)
if MODE == "paper":
    base = Image.fromarray(cv2.cvtColor(paper_bg(), cv2.COLOR_BGR2RGB)).convert("RGBA")
    b = PP["border"]; fw, fh = WW + 2 * b, WH + 2 * b; pad = PP["shadow_blur"] * 2 + PP["shadow_dy"]
    m = Image.new("L", (fw * 3, fh * 3), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, fw * 3 - 1, fh * 3 - 1], (PP["radius"] + b) * 3, fill=255); m = m.resize((fw, fh), Image.LANCZOS)
    sh = Image.new("RGBA", (fw + 2 * pad, fh + 2 * pad), C["shadow"] + (0,)); sm = Image.new("L", sh.size, 0); sm.paste(m, (pad, pad + PP["shadow_dy"]))
    sh.putalpha(sm.filter(ImageFilter.GaussianBlur(PP["shadow_blur"])).point(lambda v: v * PP["shadow_alpha"] // 255))
    base.alpha_composite(sh, (WX0 - b - pad, WY0 - b - pad))
    fr = Image.new("RGBA", (fw, fh), C["border"] + (255,)); fr.putalpha(m); base.alpha_composite(fr, (WX0 - b, WY0 - b))
    BASE = cv2.cvtColor(np.asarray(base.convert("RGB")), cv2.COLOR_RGB2BGR)
    wm = Image.new("L", (WW * 3, WH * 3), 0); ImageDraw.Draw(wm).rounded_rectangle([0, 0, WW * 3 - 1, WH * 3 - 1], PP["radius"] * 3, fill=255)
    WMASK = (np.asarray(wm.resize((WW, WH), Image.LANCZOS), np.float32) / 255)[..., None]
    WIN_BG = BASE[WY0:WY0 + WH, WX0:WX0 + WW].astype(np.float32)

def frame(win, t):
    si = seg_of(t); z = 1 + G["push"] * (t - CUTS[si]) / max(CUTS[si + 1] - CUTS[si], 1e-3)
    g = grade(fx.zoom(win, z), int(t * FPS))
    if MODE == "paper":
        img = BASE.copy(); img[WY0:WY0 + WH, WX0:WX0 + WW] = (g * WMASK + WIN_BG * (1 - WMASK)).astype(np.uint8)
    else: img = g.copy()
    part = overlay_part(t)
    if part:
        (x0, y0, x1, y1), inv, pre = part; img[y0:y1, x0:x1] = (img[y0:y1, x0:x1] * inv + pre).astype(np.uint8)
    ef = st["anim"]["end_fade_s"]
    if t > DUR - ef: img = (img * (1 - 0.85 * fx.clamp01((t - (DUR - ef)) / ef))).astype(np.uint8)
    return img

# ---------------------------------------------------------------- clip reading
def vf(w, h, cx, cy):
    return f"fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-{w})*{cx}:(ih-{h})*{cy}"
def seg_src(i):
    c = clips[i]; p = SRC(c["src"]); d = dur_of(p); need = CUTS[i + 1] - CUTS[i]; ss = max(0.0, float(c.get("ss", 0)))
    if ss + need > d - 0.05:
        ns = max(0.0, d - need - 0.1)
        if ns < ss: print(f"note: {os.path.basename(p)} is too short after {ss:.1f}s; starting at {ns:.1f}s")
        ss = ns
    return p, ss, float(c.get("cx", 0.5)), float(c.get("cy", 0.5)), d
def read_seg(i, n):
    p, ss, cx, cy, d = seg_src(i); loop = d < n / FPS + 0.1
    cmd = ["ffmpeg", "-v", "error"] + (["-stream_loop", "-1"] if loop else []) + ["-ss", f"{ss:.3f}", "-i", p, "-t", f"{n / FPS + 0.4:.3f}",
           "-vf", vf(WW, WH, cx, cy), "-an", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout; fs = WW * WH * 3
    fr = [np.frombuffer(raw, np.uint8, fs, k * fs).reshape(WH, WW, 3) for k in range(min(len(raw) // fs, n))]
    if not fr: raise SystemExit("no frames from " + p)
    while len(fr) < n: fr.append(fr[-1])
    return fr

print(f"{MODE} frame, {NSEG} clips, {DUR:.2f}s, cuts {[round(c, 2) for c in CUTS]}, {len(STICK)} stickers")

# ---------------------------------------------------------------- preview
if PREVIEW:
    ts = [min(CUTS[i] + 0.75 * (CUTS[i + 1] - CUTS[i]), DUR - 0.4) for i in range(NSEG)]
    ts += [s["t0"] + SK["pop_s"] * 0.4 for s in STICK]
    ts = sorted(set(round(x, 2) for x in ts))
    if len(ts) > 8: ts = [ts[round(k * (len(ts) - 1) / 7)] for k in range(8)]
    shots = []
    for t in ts:
        i = seg_of(t); p, ss, cx, cy, _ = seg_src(i)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{ss + t - CUTS[i]:.3f}", "-i", p, "-frames:v", "1", "-vf", vf(WW, WH, cx, cy),
                              "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
        shots.append(frame(np.frombuffer(raw, np.uint8, WW * WH * 3).reshape(WH, WW, 3), t))
    out = os.path.join(OUTD, "preview_sheet.jpg"); fx.sheet(shots, out, 4, [f"{t:.1f}s" for t in ts]); print("preview written", out); sys.exit()

# ---------------------------------------------------------------- render
T0 = time.time(); tmp = OUT.replace(".mp4", "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for i in range(NSEG):
    a, b = int(round(CUTS[i] * FPS)), (int(round(CUTS[i + 1] * FPS)) if i < NSEG - 1 else N)
    if b <= a: continue
    fr = read_seg(i, b - a)
    for j in range(b - a): enc.write(frame(fr[j], (a + j) / FPS))
    print(f"clip {i + 1}/{NSEG} {os.path.basename(clips[i]['src'])} {b - a}f", flush=True)
enc.close()

mix = fx.Mix(DUR)
if mus: mix.music(mus, m_start, float(plan["music"].get("db", st["music_db"])), 0.2, 1.2)
if plan.get("clip_audio"):
    for i in range(NSEG):
        p, ss, *_ = seg_src(i); a = fx.load_audio(p, ss, CUTS[i + 1] - CUTS[i])
        if len(a) > 64:
            k = min(len(a) // 4, int(0.02 * fx.SR)); a[:k] *= np.linspace(0, 1, k)[:, None]; a[-k:] *= np.linspace(1, 0, k)[:, None]
            mix.add(a, CUTS[i], float(plan.get("clip_db", st["clip_db"])), normalize=False)
sx = {k: fx.load_audio(P(v)) for k, v in st["sfx"].items()}
for s in STICK: mix.add(sx["pop"], s["t0"], st["sfx_db"]["pop"])
if STAMP is not None: mix.add(sx["click"], STAMP_T + STP["pop_s"] * 0.5, st["sfx_db"]["stamp"])
OUT = fx.free_path(OUT); mix.mux(tmp, OUT, st["lufs"]); print(f"wrote {OUT} in {time.time() - T0:.0f}s")
