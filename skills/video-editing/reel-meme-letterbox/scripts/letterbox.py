"""Meme letterbox reel (9:16): any clip in a letterboxed band (16:9 by default) on black, bold white meme text above
(Impact with outline, auto-fit, up to 3 lines) and optional text below - or a "comment card" variant (rounded white card
with a generic grey avatar, a typed name + comment) above the clip. Optional second phase at a time: punch-in on the
same clip or a hard swap to a second clip, with new text. Optional timed captions in a yellow outlined serif (selfie
memes) or white bold, and a "full" layout where the clip fills the frame. Keeps the clip's own sound, optional music.

Usage: python letterbox.py PLAN.json [--preview]
PLAN: {"out", "seconds", "footage_dir", "variant": "meme"|"comment", "layout": "letterbox"|"full", "band_aspect": "16:9",
       "clip": {"src", "ss", "cx", "cy"}, "top": "text", "bottom": "text",
       "comment": {"name": "sample", "text": "..."},
       "phase2": {"at": 5.0, "mode": "punch"|"swap", "src", "ss", "cx", "cy", "zoom", "fx", "fy", "top", "bottom", "sfx"},
       "captions": [{"t0", "t1", "text"}], "caption_style": "yellow_serif"|"white_bold",
       "clip_audio": true, "music": {"path", "start", "db"}}"""
import json, os, re, sys, subprocess, math
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

plan = json.load(open(sys.argv[1], encoding="utf-8")); PREVIEW = "--preview" in sys.argv
st = json.load(open(os.path.join(HERE, plan.get("style", "style.json")), encoding="utf-8"))
OUT = os.path.join(fx.out_dir(sys.argv[1]), plan["out"]); OUTD = os.path.dirname(OUT); os.makedirs(OUTD, exist_ok=True)
if not PREVIEW: OUT = fx.free_path(OUT)   # never overwrite: an existing name becomes _v2, _v3 ...
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"]); C = {k: tuple(v) for k, v in st["colors"].items()}
P = fx.resolver(sys.argv[1])
root = P(plan.get("footage_dir") or "")
SRC = lambda p: p if os.path.isabs(p) else os.path.join(root, p) if root else P(p)
VARIANT = plan.get("variant", "meme"); LAYOUT = plan.get("layout", "letterbox")
if VARIANT not in ("meme", "comment"): raise SystemExit("variant must be meme or comment")
if LAYOUT not in ("letterbox", "full"): raise SystemExit("layout must be letterbox or full")
if VARIANT == "comment" and LAYOUT == "full": raise SystemExit("the comment card needs the letterbox layout")
TP, BT, CD, CP = st["top"], st["bottom"], st["card"], st["captions"]

# ---------------------------------------------------------------- clips + timing
_DUR = {}
def dur_of(p):
    if p not in _DUR:
        if not os.path.exists(p): raise SystemExit("clip not found: " + p)
        _DUR[p] = fx.duration(p)
    return _DUR[p]
A = plan["clip"]; A_PATH = SRC(A["src"])
DUR = float(plan.get("seconds") or 0) or max(1.0, dur_of(A_PATH) - float(A.get("ss", 0)))
DUR = min(DUR, 60.0); N = int(round(DUR * FPS))
P2 = plan.get("phase2") or None
if P2:
    P2_AT = float(P2.get("at", DUR / 2))
    if not 0.3 < P2_AT < DUR - 0.3: raise SystemExit(f"phase2.at must be between 0.3 and {DUR - 0.3:.1f} s")
    if P2.get("mode", "swap") not in ("punch", "swap"): raise SystemExit("phase2.mode must be punch or swap")
    if P2.get("mode", "swap") == "swap" and not P2.get("src"): raise SystemExit("phase2 swap needs a src clip")
else: P2_AT = DUR + 1
SWAP = bool(P2 and P2.get("mode", "swap") == "swap")

def asp(v):
    if isinstance(v, (int, float)): return float(v)
    a, _, b = str(v).partition(":"); return float(a) / float(b or 1)
if LAYOUT == "full": BW, BH, BX0, BY0 = W, H, 0, 0
else:   # tall bands (4:5, 1:1) are capped in height and narrowed so the text keeps room
    ar = asp(plan.get("band_aspect", st["band"]["aspect"]))
    if not 0.5 <= ar <= 3.0: raise SystemExit("band_aspect must be between 1:2 and 3:1 (e.g. 16:9, 4:3, 1:1, 4:5)")
    BH = int(round(min(W / ar, H * st["band"].get("max_h", 0.56)))) // 2 * 2; BW = min(W, int(round(BH * ar)) // 2 * 2); BX0 = (W - BW) // 2
    BY0 = int(H * float(plan.get("band_y", st["band"]["y"])) - BH / 2)
    BY0 = max(0, min(H - BH, BY0))
BY1 = BY0 + BH

def safe_ss(path, ss, need):
    d = dur_of(path); ss = max(0.0, float(ss or 0))
    if ss > d - 0.2: print(f"warning: start {ss:.2f}s is past the end of {os.path.basename(path)} ({d:.2f}s); using 0"); ss = 0.0
    if d - ss < need: print(f"warning: {os.path.basename(path)} has only {d - ss:.1f}s after {ss:.1f}s but {need:.1f}s are needed; it loops")
    return ss

def vf(w, h, cx, cy):
    return f"fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-{w})*{cx}:(ih-{h})*{cy}"

class Reader:
    """sequential cover-cropped frames (w x h, crop position cx/cy); loops a clip that is too short"""
    def __init__(self, path, ss, need, w, h, cx=0.5, cy=0.5):
        self.w, self.h = w, h; loop = dur_of(path) - ss < need + 0.1
        cmd = ["ffmpeg", "-v", "error"] + (["-stream_loop", "-1"] if loop else []) + ["-ss", f"{ss:.3f}", "-i", path, "-t", f"{need + 0.5:.3f}",
               "-vf", vf(w, h, cx, cy), "-an", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
        self.p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); self.last = None; self.path = path
    def next(self):
        b = self.p.stdout.read(self.w * self.h * 3)
        if len(b) == self.w * self.h * 3: self.last = np.frombuffer(b, np.uint8).reshape(self.h, self.w, 3)
        if self.last is None: raise SystemExit("no frames from " + self.path)
        return self.last
    def close(self): self.p.kill()

def grab(path, t, w, h, cx, cy):
    d = dur_of(path); t = t % max(d - 0.05, 0.1) if t > d - 0.05 else t
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", "-vf", vf(w, h, cx, cy),
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    if len(raw) < w * h * 3: raise SystemExit(f"could not read a frame of {path} at {t:.2f}s")
    return np.frombuffer(raw, np.uint8, w * h * 3).reshape(h, w, 3)

A_SS = safe_ss(A_PATH, A.get("ss", 0), DUR if not SWAP else P2_AT)
A_CX, A_CY = float(A.get("cx", 0.5)), float(A.get("cy", 0.5))
if SWAP:
    B_PATH = SRC(P2["src"]); B_SS = safe_ss(B_PATH, P2.get("ss", 0), DUR - P2_AT)
    B_CX, B_CY = float(P2.get("cx", 0.5)), float(P2.get("cy", 0.5))
ZOOM = float(P2.get("zoom", st["punch"]["zoom"])) if P2 else 1.0
ZFX, ZFY = (float(P2.get("fx", 0.5)), float(P2.get("fy", 0.5))) if P2 else (0.5, 0.5)

# ---------------------------------------------------------------- text helpers
NOTDEF = {}
def drawable(text, kind):
    """drop characters the font has no glyph for (they would draw as blank boxes)"""
    f = F(kind, 80)
    if kind not in NOTDEF: nd = f.getmask("\ue000"); NOTDEF[kind] = (nd.size, bytes(nd))
    keep, drop = [], []
    for ch in text:
        if not ch.isspace():
            m = f.getmask(ch)
            if (m.size, bytes(m)) == NOTDEF[kind]: drop.append(ch); continue
        keep.append(ch)
    if drop: print(f"warning: the {kind} font has no glyph for {''.join(sorted(set(drop)))!r}; left out")
    return re.sub(r"[ \t]+", " ", "".join(keep)).strip()

def wrap(text, f, maxw):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for w_ in para.split():
            t = (cur + " " + w_) if cur else w_
            if cur and f.getlength(t) > maxw: lines.append(cur); cur = w_
            else: cur = t
        lines.append(cur)
    return [l for l in lines if l] or [""]

def ellipsize(s, f, maxw):
    while s and f.getlength(s + "…") > maxw: s = s[:-1].rstrip()
    return s + "…"

def balance(text, f, maxw, n):
    """re-wrap into the same n lines but as even as possible (no lonely last word)"""
    lo, hi = 1, int(maxw)
    while lo < hi:
        mid = (lo + hi) // 2
        if len(wrap(text, f, mid)) <= n and all(f.getlength(l) <= mid for l in wrap(text, f, mid)): hi = mid
        else: lo = mid + 1
    return wrap(text, f, lo)

def fit(text, kind, size, mn, max_lines, maxw, max_h, leading, prefer_one=0.0):
    """largest size (size..mn) where the text wraps into <= max_lines lines, each <= maxw, block <= max_h.
    prefer_one > 0: first try a single line down to size * prefer_one before wrapping."""
    if prefer_one and "\n" not in text:
        for s in range(size, max(mn, int(size * prefer_one)) - 1, -2):
            f = F(kind, s)
            if f.getlength(text) <= maxw and s * leading <= max_h: return f, [text]
    for s in range(size, mn - 1, -2):
        f = F(kind, s); ls = wrap(text, f, maxw)
        if len(ls) <= max_lines and all(f.getlength(l) <= maxw for l in ls) and s * leading * len(ls) <= max_h:
            return f, (balance(text, f, maxw, len(ls)) if len(ls) > 1 and "\n" not in text else ls)
    f = F(kind, mn); ls = wrap(text, f, maxw)
    if len(ls) > max_lines: ls = ls[:max_lines]; ls[-1] = ellipsize(ls[-1], f, maxw)
    ls = [l if f.getlength(l) <= maxw else ellipsize(l, f, maxw) for l in ls]
    print(f"warning: text too long for {max_lines} line(s) at {mn}px, cut with an ellipsis: {text[:50]!r}")
    return f, ls

def block_img(f, lines, fill, stroke, leading, outline=None):
    """centred lines with an outline; returned image is cropped to the ink (plus outline)"""
    step = int(f.size * leading); a, d = f.getmetrics(); pad = stroke + 6
    w = int(max(f.getlength(l) for l in lines)) + 2 * pad; h = step * (len(lines) - 1) + a + d + 2 * pad
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        dr.text((w / 2, pad + i * step), l, font=f, fill=fill + (255,), anchor="ma", stroke_width=stroke, stroke_fill=(outline or C["outline"]) + (255,))
    return im.crop(im.getbbox() or (0, 0, 1, 1))

def case(text, spec): return text.upper() if spec.get("case") == "upper" else text

def meme_text(text, spec, max_h, stroke_rel=None):
    text = drawable(case(text, spec), "meme")
    if not text: return None
    f, ls = fit(text, "meme", spec["size"], spec["min"], spec["max_lines"], spec["w"], max_h, spec["leading"])
    return block_img(f, ls, C["meme"], max(2, int(f.size * (stroke_rel or spec["stroke"]))), spec["leading"])

# ---------------------------------------------------------------- comment card
SS = 3
def heart(d, cx, cy, s, col, width):
    pts = []
    for k in range(64):
        t = 2 * math.pi * k / 64; x = 16 * math.sin(t) ** 3; y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s, cy - y * s))
    d.line(pts + [pts[0]], fill=col, width=width, joint="curve")

def card_img(name, text, max_h):
    w, pad, av, gap = CD["w"], CD["pad"], CD["avatar"], CD["gap"]
    x0 = pad + av + gap; tw = w - x0 - pad - (70 if CD.get("heart") else 0)
    name = drawable(name or "sample", "bold"); text = drawable(text, "text")
    fn = F("bold", CD["name_size"]); fm = F("text", CD["meta_size"])
    nh = fn.getbbox("Hg")[3]; mh = fm.getbbox("Hg")[3]
    room = max_h - 2 * pad - nh - 12 - (mh + 16)
    ft, ls = fit(text, "text", CD["text_size"], CD["text_min"], CD["text_lines"], tw, room, CD["leading"])
    lh = int(ft.size * CD["leading"]); th = lh * (len(ls) - 1) + ft.getbbox("Hg")[3]
    h = max(av + 2 * pad, pad + nh + 12 + th + 16 + mh + pad)
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], CD["radius"] * SS, fill=C["card"] + (255,))
    # generic avatar: grey circle with a lighter head + shoulders silhouette
    ax, ay = pad * SS, pad * SS; A_ = av * SS
    avm = Image.new("L", (A_, A_), 0); ImageDraw.Draw(avm).ellipse([0, 0, A_ - 1, A_ - 1], fill=255)
    avi = Image.new("RGBA", (A_, A_), C["avatar"] + (255,)); ad = ImageDraw.Draw(avi)
    ad.ellipse([A_ * 0.32, A_ * 0.18, A_ * 0.68, A_ * 0.54], fill=C["avatar_fg"] + (255,))
    ad.ellipse([A_ * 0.14, A_ * 0.62, A_ * 0.86, A_ * 1.25], fill=C["avatar_fg"] + (255,))
    avi.putalpha(avm); im.alpha_composite(avi, (ax, ay))
    if CD.get("heart"): heart(d, (w - pad - 26) * SS, (pad + nh * 0.9) * SS, 1.35 * SS, C["meta"] + (255,), int(3.2 * SS))
    im = im.resize((w, h), Image.LANCZOS); d = ImageDraw.Draw(im)
    y = pad; d.text((x0, y), name, font=fn, fill=C["name"] + (255,)); y += nh + 12
    for l in ls: d.text((x0, y), l, font=ft, fill=C["comment"] + (255,)); y += lh
    y += ft.getbbox("Hg")[3] - lh + 16; d.text((x0, y), CD.get("meta", ""), font=fm, fill=C["meta"] + (255,))
    if CD.get("shadow_alpha"):
        out = Image.new("RGBA", (w + 60, h + 60), (0, 0, 0, 0)); sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
        sh.paste(Image.new("RGBA", (w, h), (0, 0, 0, CD["shadow_alpha"])), (30, 40), im); out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
        out.alpha_composite(im, (30, 30)); return out
    return im

# ---------------------------------------------------------------- captions
CS = CP[plan.get("caption_style", "yellow_serif")] if plan.get("captions") else None
CAPS = []
for c in plan.get("captions") or []:
    t0, t1 = float(c["t0"]), float(c["t1"])
    if t1 <= t0 or t0 >= DUR: print(f"warning: caption {c.get('text', '')[:30]!r} has no time on screen; skipped"); continue
    txt = drawable(c["text"], CS["font"])
    if not txt: continue
    f, ls = fit(txt, CS["font"], CS["size"], CS["min"], CS["lines"], CS["w"], CS["size"] * 1.15 * CS["lines"], 1.1, CS.get("prefer_one", 0.72))
    CAPS.append((t0, min(t1, DUR), block_img(f, ls, C[CS["color"]], max(2, int(f.size * CS["stroke"])), 1.1)))
CAP_Y = (BY0 + BH * CP["y_band"]) if LAYOUT == "letterbox" else H * CP["y_full"]

# ---------------------------------------------------------------- pre-rendered text per phase
def phase_layers(top, bottom):
    """-> list of (image, cx, cy) static text items for one phase"""
    items = []
    if LAYOUT == "letterbox":
        if VARIANT == "meme" and top:
            im = meme_text(top, TP, BY0 - TP["gap"] - TP["min_y"])
            if im: items.append((im, W / 2, BY0 - TP["gap"] - im.height / 2))
        if bottom:
            room = BT["max_y"] - BY1 - BT["gap"]
            if room < BT["min"] * 1.1: print("warning: no room for the bottom text under this band (lower band_y or a wider band_aspect); skipped")
            else:
                im = meme_text(bottom, BT, room)
                if im: items.append((im, W / 2, BY1 + BT["gap"] + im.height / 2))
    else:
        FT = st["full_top"]
        if top:
            im = meme_text(top, TP, 520, FT["stroke"])
            if im: items.append((im, W / 2, FT["y"] + im.height / 2))
        if bottom:
            im = meme_text(bottom, BT, 360, FT["stroke"])
            if im: items.append((im, W / 2, BT["max_y"] - im.height / 2))
    return items

PH1 = phase_layers(plan.get("top", ""), plan.get("bottom", ""))
PH2 = phase_layers(P2.get("top", plan.get("top", "")), P2.get("bottom", plan.get("bottom", ""))) if P2 else PH1
CARD = None
if VARIANT == "comment":
    cm = plan.get("comment") or {}
    if not (cm.get("text") or "").strip(): raise SystemExit("comment variant needs comment.text")
    CARD = card_img(cm.get("name") or "sample", cm["text"].strip(), BY0 - CD["gap_band"] - 150)
    CARD_C = (W / 2, BY0 - CD["gap_band"] - CARD.height / 2)
    if CARD_C[1] - CARD.height / 2 < 120: print("warning: the comment card reaches the top of the frame; use a shorter comment or a lower band_y")

def paste(layer, im, cx, cy, sc=1.0, a=1.0): fx.paste(layer, im, cx, cy, sc, 0, a)

def overlay(t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fade = fx.clamp01(t / st["text_fade_s"]) if st["text_fade_s"] > 0 else 1
    for im, cx, cy in (PH2 if t >= P2_AT else PH1): paste(lay, im, cx, cy, 1, fade)
    if CARD is not None and t >= CD["delay_s"]:
        p = fx.clamp01((t - CD["delay_s"]) / CD["pop_s"]); sc = CD["pop_from"] + (1 - CD["pop_from"]) * fx.back_out(p, 2.0)
        paste(lay, CARD, CARD_C[0], CARD_C[1], sc, fx.clamp01(p * 3))
    for t0, t1, im in CAPS:
        if t0 <= t < t1: paste(lay, im, W / 2, CAP_Y)
    return lay

def ov_key(t):
    if t < st["text_fade_s"] + 0.02: return None
    if CARD is not None and t < CD["delay_s"] + CD["pop_s"] + 0.05: return None
    return (t >= P2_AT, tuple(i for i, (t0, t1, _) in enumerate(CAPS) if t0 <= t < t1))
_OV = {}
def overlay_part(t):
    k = ov_key(t)
    if k is not None and k in _OV: return _OV[k]
    lay = overlay(t); bb = lay.getbbox(); part = None
    if bb:
        a = np.asarray(lay.crop(bb), np.float32); al = a[..., 3:4] / 255; part = (bb, 1 - al, a[..., 2::-1] * al)
    if k is not None: _OV[k] = part
    return part

BG = np.zeros((H, W, 3), np.uint8); BG[:] = C["bg"][::-1]
def frame(band, t):
    if P2 and not SWAP and t >= P2_AT:
        z = 1 + (ZOOM - 1) * fx.ease_out((t - P2_AT) / st["punch"]["in_s"]); band = fx.zoom(band, z, ZFX * BW, ZFY * BH)
    img = BG.copy(); img[BY0:BY1, BX0:BX0 + BW] = band
    part = overlay_part(t)
    if part:
        (x0, y0, x1, y1), inv, pre = part; img[y0:y1, x0:x1] = (img[y0:y1, x0:x1] * inv + pre).astype(np.uint8)
    return img

def src_at(t):
    if SWAP and t >= P2_AT: return B_PATH, B_SS + t - P2_AT, B_CX, B_CY
    return A_PATH, A_SS + t, A_CX, A_CY

print(f"{VARIANT}/{LAYOUT}  {DUR:.2f}s  band {BW}x{BH} at y {BY0}-{BY1}" + (f"  phase2 {P2.get('mode', 'swap')} at {P2_AT:.2f}s" if P2 else ""))

# ---------------------------------------------------------------- preview
if PREVIEW:
    ts = [0.4]
    if CARD is not None: ts = [CD["delay_s"] + CD["pop_s"] * 0.45, 0.8]
    if P2: ts += [P2_AT - 0.2, P2_AT + 0.05, P2_AT + 0.6]
    ts += [(t0 + t1) / 2 for t0, t1, _ in CAPS]; ts.append(DUR - 0.2)
    ts = sorted(set(round(min(max(x, 0), DUR - 0.05), 2) for x in ts))[:8]; shots = []
    for t in ts:
        p, s, cx, cy = src_at(t); shots.append(frame(grab(p, s, BW, BH, cx, cy), t))
    out = os.path.join(OUTD, "preview_sheet.jpg"); fx.sheet(shots, out, 4, [f"{t:.1f}s" for t in ts]); print("preview written", out); sys.exit()

# ---------------------------------------------------------------- render
import time; T0 = time.time()
tmp = OUT.replace(".mp4", "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
n1 = min(N, int(round(P2_AT * FPS))) if SWAP else N
rd = Reader(A_PATH, A_SS, n1 / FPS, BW, BH, A_CX, A_CY)
for i in range(n1): enc.write(frame(rd.next(), i / FPS))
rd.close()
if SWAP and n1 < N:
    rd = Reader(B_PATH, B_SS, (N - n1) / FPS, BW, BH, B_CX, B_CY)
    for i in range(n1, N): enc.write(frame(rd.next(), i / FPS))
    rd.close()
enc.close()

mix = fx.Mix(DUR); SR = fx.SR
def clip_audio(path, ss, t, at):
    a = fx.load_audio(path, ss, t)
    if not len(a): print(f"note: {os.path.basename(path)} has no sound"); return
    k = min(len(a) // 4, int(0.012 * SR)); a[:k] *= np.linspace(0, 1, k)[:, None]; a[-k:] *= np.linspace(1, 0, k)[:, None]
    mix.add(a, at, plan.get("clip_db", st["clip_db"]), normalize=False)
if plan.get("clip_audio", True):
    clip_audio(A_PATH, A_SS, (P2_AT if SWAP else DUR), 0)
    if SWAP: clip_audio(B_PATH, B_SS, DUR - P2_AT, P2_AT)
if plan.get("music"):
    m = plan["music"]; mp = P(m["path"])
    mix.music(mp, float(m.get("start", 0)), float(m.get("db", st["music_db"])), 0.2, 1.0)
if P2 and P2.get("sfx"):
    sp = st["sfx"].get({"woosh": "whoosh"}.get(P2["sfx"], P2["sfx"]))
    if sp: mix.add(fx.load_audio(P(sp)), P2_AT - 0.02, st["sfx_db"])
    else: print("warning: unknown sfx", P2["sfx"], "- choose from", ", ".join(st["sfx"]))
if not np.abs(mix.m).max() > 0: print("warning: the mix is silent (no clip sound, no music)")
mix.mux(tmp, OUT, st["lufs"]); print(f"wrote {OUT} in {time.time() - T0:.0f}s")
