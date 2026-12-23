"""Typographic stack over dimmed footage (9:16).
Lines arrive on music beats and stack into a centred block that re-centres smoothly. Line markup:
  "#text"  big serif          "_text"  small italic serif       "text"  medium sans caps, letter-spaced
  "*word*" gold accent        "---"    wipe the stack            "@2026>2027"  big odometer year (last digits roll one slot later)
  "%5 text" repeat the line 5 times as a growing wall (one per repeat_beats, older copies dim); text may carry # or _ too
plan["end"] = final line shown alone (same markup). Footage clips are cycled every clip_beats beats, dimmed and desaturated.
Clips may be videos or still images (png/jpg/webp; a still gets the slow push only).
Usage: python scripts/type_stack.py PLAN.json [--preview] [--style style_x.json]   (renders go to out/ beside the plan, or $REEL_OUT)"""
import json, os, sys, re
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
F = fx.Fonts(st["fonts"]); C = {k: tuple(v) for k, v in st["colors"].items()}
A = st["anim"]; T = dict(st["timing"], **plan.get("timing", {}))
root = P(plan.get("footage_dir") or ""); mus = P(plan["music"]["path"])
SRC = lambda p: P(p if os.path.isabs(p) or not root else os.path.join(root, p))   # footage_dir + src, or src relative to the plan
if not os.path.exists(mus): raise SystemExit("music not found: " + mus)

# ------------------------------------------------------------------ text images
FIT, SH = st["fit"], st["shadow"]
FB = {k: fx.Fonts({"f": v}) for k, v in st.get("fallback_fonts", {}).items()
      if any(fx._index().get(os.path.basename(n).lower()) for n in v)}   # only scripts with an installed font
def script_of(ch):
    """None = the style font has it (Latin, general punctuation, currency); else a fallback_fonts key."""
    o = ord(ch)
    if o < 0x0250 or 0x2000 <= o <= 0x206F or 0x20A0 <= o <= 0x20CF: return None
    if 0x0900 <= o <= 0x0DFF: return "indic"
    if 0x1100 <= o <= 0x11FF or 0xAC00 <= o <= 0xD7AF: return "hangul"
    if 0x2E80 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF or 0xFF00 <= o <= 0xFFEF: return "cjk"
    return "other"
def font_for(kind, size, ch):
    k = script_of(ch)
    if k and k in FB:
        try: return FB[k]("f", size)
        except SystemExit: pass
    return F(kind, size)

def chars_of(text):
    """'of *words*' -> [(ch, gold)] per character"""
    parts = text.split("*"); return [(ch, i % 2 == 1) for i, p in enumerate(parts) for ch in p]

def pieces(chars, kind, size):
    """runs of (string, gold, font, advance); per character when letter-spaced"""
    tr = st["tracking"][kind] * size; out = []
    for ch, g in chars:
        f = font_for(kind, size, ch)
        if tr <= 0 and out and out[-1][1] == g and out[-1][2] is f: out[-1][0] += ch
        else: out.append([ch, g, f, 0])
    for p in out: p[3] = p[2].getlength(p[0]) + tr
    tw = sum(p[3] for p in out) - (tr if out else 0); return out, max(tw, 1)

def wrap(chars, kind, size, maxw):
    words, cur = [], []
    for c in chars:
        if c[0] == " ":
            if cur: words.append(cur); cur = []
        else: cur.append(c)
    if cur: words.append(cur)
    rows = []
    for wd in words:
        if rows and pieces(rows[-1] + [(" ", False)] + wd, kind, size)[1] <= maxw: rows[-1] = rows[-1] + [(" ", False)] + wd
        else: rows.append(wd)
    return rows or [[]]

def line_img(text, kind):
    if kind == "sans": text = text.upper()
    chars = chars_of(text); base = st["sizes"][kind]; maxw = W * st["max_width"]; size = base
    while pieces(chars, kind, size)[1] > maxw and size >= FIT["min_size"]: size = int(size * FIT["shrink"])
    rows = [chars]
    if size < base * FIT["wrap_below"] and " " in text.strip():   # too small on one row: wrap into 2-3 rows instead
        size = int(base * FIT["wrap_scale"])
        while True:
            rows = wrap(chars, kind, size, maxw)
            if (len(rows) <= FIT["wrap_rows"] and all(pieces(r, kind, size)[1] <= maxw for r in rows)) or size < FIT["min_size"]: break
            size = int(size * FIT["shrink"])
    f = F(kind, size); ref = f.getbbox("Hg"); rh = ref[3] - ref[1]; step = int(rh * FIT["wrap_leading"])
    h = rh + step * (len(rows) - 1); pad = FIT["pad"]
    laid = [pieces(r, kind, size) for r in rows]; tw = max(w for _, w in laid)
    im = Image.new("RGBA", (int(tw) + 2 * pad, h + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    for ri, (ps, rw) in enumerate(laid):
        x = pad + (tw - rw) / 2; yb = pad - ref[1] + f.getmetrics()[0] + ri * step   # shared baseline (fallback fonts align)
        for s, g, ff, a in ps:
            d.text((x, yb), s, font=ff, anchor="ls", fill=(C["gold"] if g else C["text"]) + (255,))
            sd.text((x, yb + SH["dy"]), s, font=ff, anchor="ls", fill=C["shadow"] + (st["shadow_alpha"],)); x += a
    from PIL import ImageFilter
    sh = sh.filter(ImageFilter.GaussianBlur(SH["blur"])); sh.alpha_composite(im)
    return sh, h

class Year:
    """Odometer number: shared prefix stays, the differing tail digits roll up inside the line box."""
    def __init__(self, a, b):
        self.a, self.b = a, b; size = st["sizes"]["year"]
        while True:
            f = F("year", size); dw = max(f.getlength(str(k)) for k in range(10)) * (1 + st["tracking"]["year"])
            if dw * len(a) <= W * st["max_width"] or size < FIT["year_min"]: break
            size = int(size * FIT["shrink"])
        self.f, self.dw = f, dw; ref = f.getbbox("0123456789"); self.top = ref[1]; self.h = ref[3] - ref[1]
        self.pad = FIT["pad"]; self.cache = {}
        self.roll = [i for i in range(len(a)) if a[i] != b[i] or any(a[j] != b[j] for j in range(i))]
    def img(self, p):
        key = round(p, 3)
        if key in self.cache: return self.cache[key]
        w = int(self.dw * len(self.a)) + 2 * self.pad; hh = self.h + 2 * self.pad
        im = Image.new("RGBA", (w, hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        for i in range(len(self.a)):
            cx = self.pad + self.dw * (i + 0.5); y0 = self.pad - self.top
            if i not in self.roll:
                ch = self.a[i]; d.text((cx - self.f.getlength(ch) / 2, y0), ch, font=self.f, fill=C["text"] + (255,)); continue
            k = self.roll.index(i); q = fx.ease_io((p * (1 + A["roll_stagger"] * len(self.roll)) - A["roll_stagger"] * k))
            shift = (self.h + self.pad) * q
            col = tuple(int(C["text"][c] + (C["gold"][c] - C["text"][c]) * q) for c in range(3))
            for ch, dy in ((self.a[i], -shift), (self.b[i], self.h + self.pad - shift)):
                d.text((cx - self.f.getlength(ch) / 2, y0 + dy), ch, font=self.f, fill=col + (255,))
        # window mask: digits only exist inside the line box (soft top/bottom edge)
        m = np.zeros(hh, np.float32); mg = A["odo_margin"]; lo, hi, e = self.pad - mg, self.pad + self.h + mg, A["odo_soft"]   # window = digit box + margin, soft edge
        m[lo:hi] = 1; m[lo:lo + e] = np.linspace(0, 1, e); m[hi - e:hi] = np.linspace(1, 0, e)
        arr = np.asarray(im).copy(); arr[..., 3] = (arr[..., 3] * m[:, None]).astype(np.uint8); im = Image.fromarray(arr)
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh.putalpha(im.getchannel("A").point(lambda v: v * st["shadow_alpha"] // 255))
        from PIL import ImageFilter
        sh = sh.filter(ImageFilter.GaussianBlur(SH["year_blur"])); out = Image.new("RGBA", im.size, (0, 0, 0, 0))
        out.alpha_composite(sh, (0, SH["year_dy"])); out.alpha_composite(im)
        if key in (0.0, 1.0): self.cache[key] = out
        return out

def parse(ln):
    ln = ln.strip(); kind = "sans"
    if ln[:1] == "#": kind, ln = "big", ln[1:].strip()
    elif ln[:1] == "_": kind, ln = "small", ln[1:].strip()
    return kind, ln

# ------------------------------------------------------------------ timeline
bt = fx.beats(mus, plan["music"]["start"], 40)
step = float(np.median(np.diff(bt))) if len(bt) > 2 else 0.5; t0 = bt[0] if bt else 0.0
grid = [t0 - step * k for k in range(int(t0 / step), 0, -1)] + bt
def bt_(i): return grid[i] if i < len(grid) else grid[-1] + (i - len(grid) + 1) * step

items, clears, rolls, sfx = [], [], [], []   # item: dict(img, h, kind, t_in, group, rep, rep_i)
group = 0; b = T["lead_beats"]; bpl = T["beats_per_line"]
def add(im, h, kind, t, **kw): items.append(dict(img=im, h=h, kind=kind, t_in=t, group=group, **kw))
def clear(t):
    global group
    if any(it["group"] == group for it in items): clears.append((group, t)); sfx.append(("clear", t - 0.15)); group += 1
for raw in plan["lines"]:
    raw = raw.strip()
    if not raw: continue
    if raw == "---": clear(bt_(b)); b += bpl; continue
    m = re.match(r"^@(\d+)\s*>\s*(\d+)$", raw)
    if m:
        a_, b2 = m.group(1), m.group(2)
        if len(a_) != len(b2): raise SystemExit("year from/to need the same number of digits")
        y = Year(a_, b2); add(y, y.h, "year", bt_(b), year=y, roll_t=bt_(b + bpl)); rolls.append(bt_(b + bpl))
        sfx += [("line", bt_(b)), ("roll", bt_(b + bpl) - 0.05)]; b += 2 * bpl; continue
    m = re.match(r"^%(\d+)\s+(.+)$", raw)
    if m:
        n = int(m.group(1)); kind, txt = parse(m.group(2)); im, h = line_img(txt, kind); rid = len(items)
        for k in range(n): add(im, h, kind, bt_(b), rep=rid); sfx.append(("line", bt_(b))); b += T["repeat_beats"]
        b += max(0, T["repeat_hold_beats"]); continue
    kind, txt = parse(raw); im, h = line_img(txt, kind); add(im, h, kind, bt_(b)); sfx.append(("line", bt_(b))); b += bpl
if plan.get("end"):
    clear(bt_(b)); b += 1
    kind, txt = parse(plan["end"]); im, h = line_img(txt, kind); add(im, h, kind, bt_(b), end=True); sfx.append(("end", bt_(b) - 0.03))
    b += T["end_beats"]
DUR = bt_(b); N = int(DUR * FPS); CLR = dict(clears)
print(f"beat {step:.3f}s  lines {len(items)}  duration {DUR:.2f}s")

# ------------------------------------------------------------------ text layer per time
def blur_im(im, r):
    if r < 0.6: return im
    a = np.asarray(im); k = int(r) * 2 + 1
    return Image.fromarray(cv2.GaussianBlur(a, (k, k), r / 2))

def text_layer(t):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); cy0 = H * st["block_cy"]; maxh = H * st["max_block_h"]
    for g in sorted({it["group"] for it in items}):
        grp = [it for it in items if it["group"] == g and it["t_in"] <= t]
        if not grp: continue
        tc = CLR.get(g); po = fx.clamp01((t - tc) / A["out_s"]) if tc is not None and t >= tc else 0.0
        if po >= 1: continue
        if tc is not None: grp = [it for it in grp if it["t_in"] < tc]
        e = [fx.ease_io((t - it["t_in"]) / A["layout_s"]) for it in grp]
        full = [it["h"] + 2 * st["gap"][it["kind"]] for it in grp]; hs = [fh * ek for fh, ek in zip(full, e)]; tot = sum(hs)
        top = cy0 - tot / 2 if tot <= maxh else cy0 + maxh / 2 - tot
        y = top
        for it, ek, hh, fh in zip(grp, e, hs, full):
            yc = y + fh / 2; y += hh   # a growing slot opens downward: the new line never overlaps the one above
            pin = fx.clamp01((t - it["t_in"]) / A["in_s"]); pe = fx.ease_out(pin)
            a = pe * (1 - fx.ease_io(po))
            if "rep" in it:   # older copies in a repeat wall dim
                newer = sum(fx.ease_io((t - o["t_in"]) / A["in_s"]) for o in grp if o.get("rep") == it["rep"] and o["t_in"] > it["t_in"])
                a *= max(A["repeat_min"], 1 - A["repeat_dim"] * newer)
            if yc < H * A["edge_fade"] or yc > H * (1 - A["edge_fade"]): a *= 0.0 if (yc < 0 or yc > H) else 0.5
            im = it["year"].img(fx.clamp01((t - it["roll_t"]) / A["roll_s"])) if "year" in it else it["img"]
            im = blur_im(im, A["blur"] * (1 - pe) + A["clear_blur"] * po)
            if "end" in it:
                a *= 1 - fx.clamp01((t - (DUR - A["end_fade_s"])) / A["end_fade_s"])
            sc = A["scale_from"] + (1 - A["scale_from"]) * pe
            fx.paste(layer, im, W / 2, yc + A["rise"] * (1 - pe) - A["out_rise"] * fx.ease_io(po), sc, 0, a)
    return layer

# ------------------------------------------------------------------ footage
clips = plan["clips"]; cb = T["clip_beats"]
STILL = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")
def is_still(p): return os.path.splitext(p)[1].lower() in STILL
_still = {}
def still(p, cx):
    if p not in _still:
        im = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)   # drops alpha; works with non-ASCII paths
        if im is None: raise SystemExit("cannot read image " + p + " (use png/jpg/webp)")
        _still[p] = fx.cover(im, W, H, cx)
    return _still[p]
_dur = {}
def clip_len(p):
    if p not in _dur:
        if not os.path.exists(p): raise SystemExit("clip not found: " + p)
        try: _dur[p] = fx.duration(p)
        except ValueError: raise SystemExit("cannot read clip length: " + p)
    return _dur[p]
segs = []; k = 0; nxt = {}
while True:
    a_, b_ = bt_(k * cb) if k else 0.0, bt_((k + 1) * cb)
    if a_ >= DUR: break
    ci = k % len(clips); c = clips[ci]; src = SRC(c["src"]); L = min(b_, DUR) - a_; base = float(c.get("ss", 0))
    if is_still(src): ss = 0.0
    else:   # a clip used again continues where it stopped; wraps back when it would run past the end of the file
        dur = clip_len(src); ss = nxt.get(ci, base)
        if ss + L > dur - 0.1: ss = base if base + L <= dur - 0.1 else max(0.0, min(dur - L - 0.1, dur - 0.2))
        nxt[ci] = ss + L
    segs.append(dict(src=src, ss=ss, a=a_, b=min(b_, DUR), cx=c.get("cx", 0.5), still=is_still(src)))
    k += 1
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
G = st["grade"]; VIG = (1 - G["vignette"] * (((_xx - W / 2) / W) ** 2 + ((_yy - H / 2) / H) ** 2) * 2.2).clip(0, 1)
VIG8 = cv2.merge([(VIG * 255).astype(np.uint8)] * 3); del _yy, _xx
_v = np.arange(256, dtype=np.float32); _c = (_v - 128) * G["contrast"] + 128     # contrast + warm + dim as one per-channel LUT
LUT = np.clip(np.stack([_c * (2 - G["warm"]), _c, _c * G["warm"]], -1) * G["dim"], 0, 255).astype(np.uint8).reshape(256, 1, 3)
def grade(img, lt, ln):
    img = fx.zoom(img, 1 + G["push"] * lt / max(ln, 1e-3))
    g3 = cv2.cvtColor(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    img = cv2.addWeighted(img, G["sat"], g3, 1 - G["sat"], 0)
    return cv2.multiply(cv2.LUT(img, LUT), VIG8, scale=1 / 255)
_rng = np.random.default_rng(5); GR = []
for _ in range(6):   # a few pre-made grain frames, cycled (saturating add/subtract keeps it uint8)
    n = cv2.resize(_rng.normal(0, G["grain"], (H // 2, W // 2)).astype(np.float32), (W, H))
    GR.append((cv2.merge([np.clip(n, 0, 255).astype(np.uint8)] * 3), cv2.merge([np.clip(-n, 0, 255).astype(np.uint8)] * 3)))
_gi = [0]
def grain(x):
    if G["grain"] <= 0: return x
    p, m = GR[_gi[0] % len(GR)]; _gi[0] += 1
    return cv2.subtract(cv2.add(x, p), m)
def comp(img, layer):
    bb = layer.getbbox()
    if not bb: return img
    x0, y0, x1, y1 = bb; img = img.copy()
    img[y0:y1, x0:x1] = fx.composite(img[y0:y1, x0:x1], layer.crop(bb)); return img

if PREVIEW:
    want = [it["t_in"] + 0.7 for it in items if "rep" not in it] + [r + A["roll_s"] + 0.2 for r in rolls]
    reps = [it for it in items if "rep" in it]
    if reps: want.append(reps[-1]["t_in"] + 0.6)
    want = sorted(set(min(w, DUR - 0.6) for w in want))
    keep = {min(r + A["roll_s"] + 0.2, DUR - 0.6) for r in rolls}
    if len(want) > 8:
        rest = [w for w in want if w not in keep]; n = 8 - len(keep)
        want = sorted(keep | {rest[int(round(i * (len(rest) - 1) / max(n - 1, 1)))] for i in range(n)})
    shots = []
    for t in want:
        s = next(s for s in segs if s["a"] <= t < s["b"] or s is segs[-1])
        if s["still"]: f = still(s["src"], s["cx"])
        else: f = fx.cover(fx.grab(s["src"], max(0.0, min(s["ss"] + t - s["a"], clip_len(s["src"]) - 0.2)), W, H), W, H, s["cx"])
        shots.append(comp(grain(grade(f, t - s["a"], s["b"] - s["a"])), text_layer(t)))
    fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 4, [f"{t:.1f}s" for t in want]); print("preview written"); sys.exit()

tmp = os.path.join(OUTD, "_video_ts.mp4"); enc = fx.Encoder(tmp, W, H, FPS); i = 0
for s in segs:
    n = int(round(s["b"] * FPS)) - i
    if n <= 0: continue
    fr = [still(s["src"], s["cx"])] * n if s["still"] else fx.read_clip(s["src"], s["ss"], n, W, H, FPS, 1.0, s["cx"])
    for j, f in enumerate(fr):
        t = (i + j) / FPS; g = grade(f, j / FPS, n / FPS)
        ed = A["end_dark_s"]
        if t > DUR - ed: g = cv2.convertScaleAbs(g, alpha=1 - fx.clamp01((t - (DUR - ed)) / ed) * A["end_dark"])
        enc.write(comp(grain(g), text_layer(t)))
    i += n
enc.close()

mix = fx.Mix(DUR); mix.music(mus, plan["music"]["start"], plan["music"].get("db", 0), 0.05, 1.2)
for kind, t in sfx:
    p = st["sfx"].get(kind)
    if p and plan.get("sfx", True): mix.add(fx.load_audio(P(p)), max(t, 0), st["sfx_db"][kind])
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); mix.mux(tmp, out, st["lufs"]); print("wrote", out)
