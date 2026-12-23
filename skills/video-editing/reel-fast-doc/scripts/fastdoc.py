"""Fast documentary explainer renderer (9:16).
A sequence of hard-cut cards, each lasting N music beats (or listed seconds):
  word    - big bold words centred on black (white in light theme); a [bracketed] word gets a yellow box that wipes in
  number  - huge number slam (scale down + shake + white flash) with a label under it
  image   - a still shown black & white with grain, an RGB-split glitch on entry and a slow push, caption at the bottom
  article - an image as a tilted white rounded card with drop shadow on a dark textured background, yellow marker sweep
  title   - chrome / metallic gradient title with a light sweep
Cards may also be given as text lines: "w: text [word]", "n: 62 | label", "i: path | caption", "a: path | caption | 0.3", "t: TITLE".
Usage: python scripts/fastdoc.py PLAN.json [--preview]   (renders go to out/ beside the plan, or $REEL_OUT)"""
import json, os, re, sys, math
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter, ImageOps
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

plan = json.load(open(sys.argv[1], encoding="utf-8")); PREVIEW = "--preview" in sys.argv
PLAND = os.path.dirname(os.path.abspath(sys.argv[1]))
_P = fx.resolver(sys.argv[1])
def resolve(p):
    """absolute paths as-is; relative paths: the plan's folder first, then the skill folder"""
    q = _P(p)
    if q and os.path.exists(q): return q
    raise SystemExit(f"file not found: {p} (looked next to the plan and in the skill folder)")
OUTD = os.path.dirname(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); os.makedirs(OUTD, exist_ok=True)
st = json.load(open(os.path.join(HERE, plan.get("style", "style.json")), encoding="utf-8"))
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"])
TH = {k: tuple(v) for k, v in st["themes"][plan.get("theme", "dark")].items()}
HL = tuple(st["highlight"])
rng = np.random.default_rng(7)

# ---------------------------------------------------------------- cards
KIND = {"w": "word", "n": "number", "i": "image", "a": "article", "t": "title"}
def parse(c):
    if isinstance(c, dict): return dict(c)
    m = re.match(r"^\s*([wnait])\s*:\s*(.*)$", c, re.I)
    if not m: raise SystemExit("bad card line: " + c)
    k = KIND[m.group(1).lower()]; parts = [p.strip() for p in m.group(2).split("|")]
    if k == "word": return {"type": k, "text": m.group(2).strip()}
    if k == "title": return {"type": k, "text": m.group(2).strip()}
    if k == "number": return {"type": k, "value": parts[0], "label": parts[1] if len(parts) > 1 else ""}
    d = {"type": k, "src": parts[0], "caption": parts[1] if len(parts) > 1 else ""}
    if k == "article" and len(parts) > 2 and parts[2]: d["hl_y"] = float(parts[2])
    return d
cards = [parse(c) for c in plan["cards"]]
if not cards: raise SystemExit("no cards")

# ---------------------------------------------------------------- timeline
mus = plan.get("music"); default_beats = plan.get("beats_per_card", 2)
if mus and plan.get("timing", "beats") == "beats":
    mpath = resolve(mus["path"]); bt = fx.beats(mpath, mus.get("start", 0), 60)
    if len(bt) < 2: raise SystemExit(f"no beats found after song start {mus.get('start', 0)} s - lower the song start, pick another song, or use card seconds")
    step = float(np.median(np.diff(bt))); ph = bt[0] % step          # shift the song so a beat lands on t = 0
    mus_start = mus.get("start", 0) + ph
    grid = sorted({round(b - ph, 4) for b in bt if b - ph > 0.05})
    back = [round(k * step, 4) for k in range(1, int(grid[0] / step + 0.5))] if grid else []
    grid = [0.0] + back + grid
    def beat_time(i): return grid[i] if i < len(grid) else grid[-1] + (i - len(grid) + 1) * step
    cuts = [0.0]; bi = 0
    for c in cards: bi += int(c.get("beats", default_beats)); cuts.append(beat_time(bi))
else:
    mus_start = mus.get("start", 0) if mus else 0
    cuts = [0.0]
    for c in cards: cuts.append(cuts[-1] + float(c.get("s", plan.get("seconds_per_card", 1.2))))
DUR = cuts[-1]; print("cuts", [round(x, 2) for x in cuts], "dur", round(DUR, 2))

# ---------------------------------------------------------------- helpers
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
RAD = (((_xx - W / 2) / W) ** 2 + ((_yy - H / 2) / H) ** 2) * 2.2     # vignette field, computed once
del _yy, _xx
def blank(col): return Image.new("RGB", (W, H), col)
def to_bgr(im): return np.asarray(im.convert("RGB"))[..., ::-1].copy()
def flash(img, a): return img if a <= 0.01 else (img.astype(np.float32) * (1 - a) + 255 * a).astype(np.uint8)
GR = [cv2.resize(rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32), (W, H)) for _ in range(6)]
_GC = {}
def grain(img, amt, i):
    """film grain via saturating uint8 add/subtract of cached noise (fast)"""
    if amt <= 0: return img
    if amt not in _GC: _GC[amt] = [(cv2.merge([np.clip(g * amt, 0, 255).astype(np.uint8)] * 3), cv2.merge([np.clip(-g * amt, 0, 255).astype(np.uint8)] * 3)) for g in GR]
    p, n = _GC[amt][i % len(GR)]; return cv2.subtract(cv2.add(img, p), n)

def comp(img, layer):
    """alpha-composite an RGBA PIL layer onto a BGR frame, only inside the layer's bounding box"""
    bb = layer.getbbox()
    if not bb: return img
    x0, y0, x1, y1 = bb; a = np.asarray(layer.crop(bb)); al = a[..., 3:4].astype(np.float32) / 255
    out = img.copy(); out[y0:y1, x0:x1] = (img[y0:y1, x0:x1].astype(np.float32) * (1 - al) + a[..., :3][..., ::-1] * al).astype(np.uint8)
    return out

def glitch(img, amt, seed):
    """RGB split + a few horizontal slice offsets; amt 0..1"""
    if amt <= 0.01: return img
    r = np.random.default_rng(seed); dx = int(st["image"]["glitch_px"] * amt); out = img.copy()
    out[..., 2] = np.roll(img[..., 2], dx, 1); out[..., 0] = np.roll(img[..., 0], -dx, 1)
    for _ in range(5):
        y0 = int(r.integers(0, H - 40)); h = int(r.integers(12, 90)); s = int(r.normal(0, 70 * amt))
        out[y0:y0 + h] = np.roll(out[y0:y0 + h], s, 1)
    return out

def load_image(src, matte=(255, 255, 255)):
    """RGB image; transparent areas are flattened onto `matte` (white for article cards, grey for stills)"""
    im = ImageOps.exif_transpose(Image.open(resolve(src)))
    if im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA"); bg = Image.new("RGBA", im.size, tuple(matte) + (255,)); bg.alpha_composite(im); im = bg
    return im.convert("RGB")

def wrap(words, f, maxw):
    lines, cur = [], []
    for w in words:
        t = " ".join(x[0] for x in cur + [w])
        if cur and f.getlength(t) > maxw: lines.append(cur); cur = [w]
        else: cur.append(w)
    if cur: lines.append(cur)
    return lines

def caption_layer(layer, text, a=1.0, dy=0):
    if not text or a <= 0.01: return
    c = st["caption"]; f = F("caption", c["size"]); words = [(w, 0) for w in text.split()]
    lines = wrap(words, f, W * c["width"] - 2 * c["pad"]); lh = int(c["size"] * 1.22)
    tw = max(f.getlength(" ".join(w[0] for w in ln)) for ln in lines)
    bw, bh = int(tw + 2 * c["pad"] + c["bar"]), int(lh * len(lines) + 2 * c["pad"] - (lh - c["size"]) + 8)
    box = Image.new("RGBA", (bw, bh), tuple(c["box"]) + (int(255 * c["box_a"]),)); d = ImageDraw.Draw(box)
    d.rectangle([0, 0, c["bar"] - 1, bh], fill=HL + (255,))
    for k, ln in enumerate(lines):
        d.text((c["bar"] + c["pad"], c["pad"] + k * lh), " ".join(w[0] for w in ln), font=f, fill=tuple(c["ink"]) + (255,))
    fx.paste(layer, box, W / 2, H * c["y"] + dy, 1.0, 0, a)

# ---------------------------------------------------------------- card renderers: setup once, frame(lt) per frame
class Word:
    def __init__(s, c, n):
        s.n = n; w = st["word"]; toks = []; inside = False
        for raw in c["text"].split():
            if raw.startswith("["): inside = True
            toks.append((raw.replace("[", "").replace("]", ""), inside))
            if "]" in raw: inside = False
        size = w["size"]
        while True:
            f = F("bold", size); lines = wrap(toks, f, W * w["width"])
            if (len(lines) <= w["max_lines"] and max(f.getlength(t) for t, _ in toks) <= W * w["width"]) or size <= w["min_size"]: break
            size = int(size * 0.92)
        s.f = f; lh = int(size * w["line_h"]); top = H / 2 - lh * len(lines) / 2; s.items = []; s.boxes = []
        asc = f.getbbox("Hg", anchor="ls"); sp = f.getlength(" "); k = 0
        stg = min(w["stagger"], 0.3 * n / FPS / max(1, len(toks)))   # long lines on short cards: all words in by 30% of the card
        for li, ln in enumerate(lines):
            lw = f.getlength(" ".join(t for t, _ in ln)); x = W / 2 - lw / 2; base = top + li * lh + size * 0.86
            run = None
            for t, h in ln:
                tw = f.getlength(t); s.items.append((t, x, base, h, k * stg)); k += 1
                if h:
                    if run is None: run = [x, x + tw]
                    else: run[1] = x + tw
                elif run: s.boxes.append((run, base)); run = None
                x += tw + sp
            if run: s.boxes.append((run, base))
        s.asc = asc; s.t_hl = k * stg + w["hl_delay"]; s.t_all = (k - 1) * stg; s.done = None
        if len(lines) > w["max_lines"]: print(f"warning: word card needs {len(lines)} lines at {size}px - keep cards short")
    def frame(s, lt):
        w = st["word"]
        if s.done is not None: return s.done
        im = blank(TH["bg"]); d = ImageDraw.Draw(im); pad = w["hl_pad"]
        p = fx.ease_out((lt - s.t_hl) / w["hl_wipe"])
        for (x0, x1), base in s.boxes:
            if p > 0: d.rectangle([x0 - pad, base + s.asc[1] - pad * 0.6, x0 - pad + (x1 - x0 + 2 * pad) * p, base + s.asc[3] + pad * 0.6], fill=HL)
        for t, x, base, h, t0 in s.items:
            if lt >= t0: d.text((x, base), t, font=s.f, fill=TH["ink"], anchor="ls")
        if p > 0:   # highlighted words turn dark only where the yellow box has already wiped in
            im2 = im.copy(); d2 = ImageDraw.Draw(im2)
            for t, x, base, h, t0 in s.items:
                if h and lt >= t0: d2.text((x, base), t, font=s.f, fill=TH["hl_ink"], anchor="ls")
            for (x0, x1), base in s.boxes:
                r = (int(x0 - pad), int(base + s.asc[1] - pad), int(x0 - pad + (x1 - x0 + 2 * pad) * p), int(base + s.asc[3] + pad))
                if r[2] > r[0]: im.paste(im2.crop(r), r[:2])
        out = to_bgr(im)
        if lt >= s.t_all and (not s.boxes or p >= 1): s.done = out     # every word in and the wipe finished: static from here
        return out

class Number:
    def __init__(s, c, n):
        nb = st["number"]; size = nb["size"]
        while True:
            s.num = fx.text_img(str(c["value"]), F("number", size), TH["ink"])
            if s.num.width - 40 <= W * nb["width"] or size < 120: break
            size = int(size * 0.92)
        s.size = size; s.label = c.get("label", ""); s.lab = s.label_img(s.label) if s.label else None
    @staticmethod
    def label_img(text):
        """label wrapped to number.width, max label_lines lines, shrinking down to label_min"""
        nb = st["number"]; size = nb["label_size"]; maxw = W * nb["width"]; toks = [(t, 0) for t in text.split()]
        while True:
            f = F("label", size); lines = wrap(toks, f, maxw)
            fits = len(lines) <= nb["label_lines"] and max(f.getlength(" ".join(t for t, _ in ln)) for ln in lines) <= maxw
            if fits or size <= nb["label_min"]: break
            size = max(nb["label_min"], int(size * 0.92))
        if not fits:   # still too long at the minimum size: keep the first lines and end with an ellipsis
            lines = lines[:nb["label_lines"]]
            while lines[-1] and f.getlength(" ".join(t for t, _ in lines[-1]) + "...") > maxw: lines[-1] = lines[-1][:-1]
            lines[-1] = lines[-1] + [("...", 0)] if lines[-1] else [("...", 0)]
            print("warning: number label too long, cut to", nb["label_lines"], "lines")
        lh = int(size * 1.2); strs = [" ".join(t for t, _ in ln) for ln in lines]
        tw = int(max(f.getlength(x) for x in strs)) + 16; im = Image.new("RGBA", (tw, lh * len(strs) + int(size * 0.3)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        for k, x in enumerate(strs): d.text((tw / 2, k * lh + size), x, font=f, fill=TH["label"] + (255,), anchor="ms")
        return im
    def frame(s, lt):
        nb = st["number"]; layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ti = nb["impact"]
        p = fx.ease_out(lt / ti); sc = nb["from_scale"] + (1 - nb["from_scale"]) * p
        sh = max(0.0, 1 - (lt - ti) / nb["shake_s"]) if lt >= ti else 0
        r = np.random.default_rng(int(lt * 1000)); dx, dy = (r.normal(0, 1, 2) * nb["shake_px"] * sh) if sh else (0, 0)
        cy = H * nb["y"]; fx.paste(layer, s.num, W / 2 + dx, cy + dy, sc, 0, fx.clamp01(lt / 0.05))
        under = cy + s.size * 0.62
        q = fx.ease_out((lt - ti - 0.05) / 0.25)
        if q > 0:
            d = ImageDraw.Draw(layer); rw = nb["rule_w"] * q
            d.rectangle([W / 2 - rw / 2, under, W / 2 + rw / 2, under + nb["rule_h"]], fill=HL + (255,))
            if s.lab: fx.paste(layer, s.lab, W / 2, under + nb["rule_h"] + nb["label_gap"] + s.lab.height / 2 - 20 + (1 - q) * 30, 1.0, 0, q)
        img = comp(np.full((H, W, 3), TH["bg"][::-1], np.uint8), layer)
        if lt >= ti: img = flash(img, nb["flash"] * max(0, 1 - (lt - ti) / 0.12))
        return img

class Still:
    def __init__(s, c, n):
        g = st["image"]; s.n = n; s.cap = c.get("caption", "")
        im = np.asarray(load_image(c["src"], (40, 40, 40)))[..., ::-1]
        gray = cv2.cvtColor(fx.cover(im, W, H), cv2.COLOR_BGR2GRAY).astype(np.float32)
        gray = np.clip((gray - 128) * g["contrast"] + 128, 0, 255)
        vig = 1 - g["vignette"] * RAD
        s.base = cv2.cvtColor((gray * vig).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    def frame(s, lt):
        g = st["image"]; dur = s.n / FPS
        img = fx.zoom(s.base, 1.02 + g["push"] * lt / dur)
        img = grain(img, g["grain"], int(lt * FPS))
        img = glitch(img, 1 - lt / g["glitch_s"], int(lt * FPS) + 11) if lt < g["glitch_s"] else img
        if s.cap:
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); q = fx.ease_out((lt - 0.12) / 0.2)
            caption_layer(layer, s.cap, q, (1 - q) * 30); img = comp(img, layer)
        return img

class Article:
    def __init__(s, c, n):
        a = st["article"]; s.n = n; s.cap = c.get("caption", ""); s.hl_y = float(c.get("hl_y", a["hl_y"]))
        src = load_image(c["src"]); s.iw = a["card_w"] - 2 * a["pad"]; vmax = int(s.iw * a["aspect"])
        ih = max(1, int(round(src.height * s.iw / src.width)))           # keep the aspect ratio
        s.inner = np.asarray(src.resize((s.iw, ih), Image.LANCZOS)).copy()
        s.vh = min(vmax, max(ih, a["min_h"]))                              # short / landscape images: the card shrinks to the image
        if ih < s.vh:                                                       # very thin strips: centre on white
            t0 = (s.vh - ih) // 2; s.inner = np.vstack([np.full((t0, s.iw, 3), 255, np.uint8), s.inner, np.full((s.vh - ih - t0, s.iw, 3), 255, np.uint8)])
        s.hh = max(8, min(s.vh, int(vmax * a["hl_h"])))
        cw, chh = a["card_w"], s.vh + 2 * a["pad"]; s.cw, s.ch = cw, chh
        m = Image.new("L", (cw, chh), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, cw - 1, chh - 1], a["radius"], fill=255); s.mask = m
        # dark textured background: heavily darkened blurred image + static fine noise
        bgimg = np.asarray(src.convert("L").resize((W // 8, H // 8)), np.float32)
        bgimg = cv2.resize(cv2.GaussianBlur(bgimg, (0, 0), 3), (W, H))
        base = np.float32(a["bg"][0]) + bgimg * a["bg_texture"] * 0.35 + rng.normal(0, 7, (H, W)).astype(np.float32)
        base *= 1 - 0.5 * RAD
        s.bg = cv2.cvtColor(np.clip(base, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    def frame(s, lt):
        a = st["article"]; dur = s.n / FPS; pad = a["pad"]
        z = 1 + a["push"] * lt / dur
        if getattr(s, "done", None) is not None: return grain(fx.zoom(s.done, z), st["grain"], int(lt * FPS))
        off = 0
        card = np.full((s.ch, s.cw, 3), 255, np.uint8); card[pad:pad + s.vh, pad:pad + s.iw] = s.inner[off:off + s.vh]
        p = fx.ease_out((lt - a["hl_start"]) / a["hl_wipe"])
        if p > 0:
            hh = s.hh; y0 = int(pad + s.hl_y * s.vh - hh / 2 - off * 0); y0 = max(pad, min(y0, pad + s.vh - hh))
            x1 = pad + int(s.iw * 0.92 * p) + 10; reg = card[y0:y0 + hh, pad - 6:x1].astype(np.float32)
            card[y0:y0 + hh, pad - 6:x1] = (reg * (np.float32(HL) / 255)).astype(np.uint8)
        cim = Image.fromarray(card).convert("RGBA"); cim.putalpha(s.mask)
        q = fx.ease_out(lt / 0.28); scl = 0.9 + 0.1 * q; rot = a["tilt"] + (1 - q) * -4
        cy = H * 0.45 + (1 - q) * 140
        small = cim.resize((int(s.cw * scl), int(s.ch * scl)), Image.BICUBIC).rotate(rot, Image.BICUBIC, expand=True)
        if q < 1 or getattr(s, "sh", None) is None:
            sh = Image.new("RGBA", small.size, (0, 0, 0, 0)); sh.putalpha(small.getchannel("A").point(lambda v: v * a["shadow_a"] // 255))
            s.sh = sh.resize((sh.width // 4, sh.height // 4)).filter(ImageFilter.GaussianBlur(a["shadow_blur"] / 4)).resize(small.size)
        sh = s.sh
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        fx.paste(layer, sh, W / 2, cy + a["shadow_dy"], 1.0, 0, fx.clamp01(lt / 0.1)); fx.paste(layer, small, W / 2, cy, 1.0, 0, fx.clamp01(lt / 0.06))
        if s.cap: c = fx.ease_out((lt - 0.2) / 0.2); caption_layer(layer, s.cap, c, (1 - c) * 30)
        img = comp(s.bg, layer)
        if q >= 1 and p >= 1 and (not s.cap or lt > 0.4): s.done = img     # card finished animating: reuse it, only push in
        return grain(fx.zoom(img, z), st["grain"], int(lt * FPS))

class Title:
    def __init__(s, c, n):
        t = st["title"]; text = c["text"].upper(); size = t["size"]
        while True:
            f = F("chrome", size); lines = wrap([(w, 0) for w in text.split()], f, W * t["width"])
            if (max(f.getlength(" ".join(x[0] for x in ln)) for ln in lines) <= W * t["width"] and len(lines) <= 3) or size < 70: break
            size = int(size * 0.92)
        lh = int(size * 1.08); pad = 40; tw = int(max(f.getlength(" ".join(x[0] for x in ln)) for ln in lines)) + 2 * pad; th = lh * len(lines) + 2 * pad
        m = Image.new("L", (tw, th), 0); d = ImageDraw.Draw(m)
        for k, ln in enumerate(lines):
            d.text((tw / 2, pad + k * lh + size * 0.86), " ".join(x[0] for x in ln), font=f, fill=255, anchor="ms")
        mask = np.asarray(m, np.float32) / 255
        # chrome gradient per text line: bright sky top, dark horizon, warm ground, bright lower edge
        stops = [(0.0, (255, 255, 255)), (0.42, (160, 176, 198)), (0.5, (34, 38, 52)), (0.56, (96, 80, 72)), (0.8, (226, 220, 210)), (1.0, (150, 150, 158))]
        col = np.zeros((th, 3), np.float32)
        for y in range(th):
            k = min(len(lines) - 1, max(0, (y - pad) // lh)); v = fx.clamp01((y - pad - k * lh - size * 0.86 + size * 0.72) / (size * 0.74))
            for (a0, c0), (a1, c1) in zip(stops, stops[1:]):
                if a0 <= v <= a1: u = (v - a0) / (a1 - a0); col[y] = np.float32(c0) * (1 - u) + np.float32(c1) * u; break
        rgb = np.repeat(col[:, None, :], tw, 1)
        edge = cv2.dilate(mask, np.ones((2 * t["stroke"] + 1, 2 * t["stroke"] + 1), np.uint8)) - mask
        rgb = rgb * mask[..., None] + np.float32([200, 210, 225]) * edge[..., None]
        glow = cv2.GaussianBlur(np.maximum(mask, edge), (0, 0), 18) * 0.45
        s.alpha = np.clip(np.maximum(mask + edge, glow), 0, 1); s.rgb = rgb; s.mask = mask; s.glowc = glow
        s.tw, s.th = tw, th; s.xx = np.arange(tw, dtype=np.float32)[None, :] + 0.45 * np.arange(th, dtype=np.float32)[:, None]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        s.bg = np.clip(6 + 26 * np.exp(-(((xx - W / 2) / (W * 0.55)) ** 2 + ((yy - H * t["y"]) / (H * 0.25)) ** 2)), 0, 255).astype(np.uint8)
        s.bg = cv2.cvtColor(s.bg, cv2.COLOR_GRAY2BGR)
    def frame(s, lt):
        t = st["title"]; p = fx.clamp01((lt - t["sweep_start"]) / t["sweep_s"])
        if 0 < p < 1 or getattr(s, "still", None) is None:
            cen = -0.3 * s.tw + p * 1.9 * s.tw if 0 < p < 1 else -9e9
            sweep = np.exp(-((s.xx - cen) / (s.tw * 0.06)) ** 2) * 0.85 * (s.mask + 0.4 * (s.alpha - s.mask).clip(0))
            rgb = s.rgb + (255 - s.rgb) * sweep[..., None]; rgb = rgb + np.float32([170, 190, 230]) * (s.glowc * (1 - s.mask))[..., None]
            im = np.dstack([np.clip(rgb, 0, 255), s.alpha * 255]).astype(np.uint8)
            if not 0 < p < 1: s.still = im
        else: im = s.still
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); q = fx.ease_out(lt / 0.4)
        fx.paste(layer, Image.fromarray(im, "RGBA"), W / 2, H * t["y"], 1.08 - 0.08 * q + 0.02 * lt, 0, fx.clamp01(lt / 0.15))
        return grain(comp(s.bg, layer), st["grain"], int(lt * FPS))

R = {"word": Word, "number": Number, "image": Still, "article": Article, "title": Title}
spans = [(int(round(cuts[k] * FPS)), int(round(cuts[k + 1] * FPS))) for k in range(len(cards))]

if PREVIEW:
    idx = list(range(len(cards)))
    if len(idx) > 8: idx = [idx[round(k * (len(idx) - 1) / 7)] for k in range(8)]
    shots = []
    for k in idx:
        n = spans[k][1] - spans[k][0]; r = R[cards[k]["type"]](cards[k], n); shots.append(r.frame(n * 0.7 / FPS))
    fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 4, [cards[k]["type"] for k in idx]); print("preview written"); sys.exit()

tmp = os.path.join(OUTD, "_fastdoc_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS); cutfx = 0
for k, (c, (a, b)) in enumerate(zip(cards, spans)):
    n = b - a; r = R[c["type"]](c, n); print(f"card {k} {c['type']} {n}f")
    mode = c.get("cut") or ("glitch" if (k % 2 == 0) else "flash")
    for i in range(n):
        f = r.frame(i / FPS)
        if k > 0 and c["type"] != "image":
            if mode == "flash" and i < len(st["cut"]["flash"]): f = flash(f, st["cut"]["flash"][i])
            if mode == "glitch" and i < st["cut"]["glitch_frames"]: f = glitch(f, 1 - i / st["cut"]["glitch_frames"] * 0.5, k * 31 + i)
        if k == len(cards) - 1: f = (f * (1 - fx.clamp01((i - (n - 10)) / 10))).astype(np.uint8)
        enc.write(f)
enc.close()

mix = fx.Mix(DUR)
if mus: mix.music(resolve(mus["path"]), mus_start, mus.get("db", st["music_db"]), 0.05, 1.0)
for k, c in enumerate(cards):
    sfx = resolve(c["sfx"]) if c.get("sfx") else ("" if "sfx" in c or not st["sfx"].get(c["type"]) else _P(st["sfx"][c["type"]]))
    if not sfx: continue
    t = cuts[k] + (st["number"]["impact"] - 0.04 if c["type"] == "number" else -0.03 if c["type"] == "word" else -0.1)
    mix.add(fx.load_audio(sfx), t, st["sfx_db"].get(c["type"], -14))
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); mix.mux(tmp, out, st["lufs"]); print("wrote", out)
