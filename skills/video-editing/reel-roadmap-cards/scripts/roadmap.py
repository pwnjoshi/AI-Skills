"""Roadmap / step-cards reel renderer (9:16).
Moody b-roll (desaturated, cool, dark, vignette + grain, slow push) cut on music beats; a persistent header pill on top;
one cream "ticket" card per step (outlined accent numeral on the stub, dashed divider, side notches, bold title + sub line
with nice "A -> B" arrows, optional thumbnail) that flips in and slides out every N beats with a click; progress dots;
a CTA pill bouncing in at the end. Design values live in style.json.
Usage: python scripts/roadmap.py PLAN.json [--preview] [--style style_x.json]   (renders go to out/ beside the plan, or $REEL_OUT)"""
import json, os, sys, math
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter, ImageFont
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
CD, AN, HD, CT, DT = st["card"], st["anim"], st["header"], st["cta"], st["dots"]
root = P(plan.get("footage_dir") or "")
SRC = lambda p: P(p if os.path.isabs(p) or not root else os.path.join(root, p))   # footage_dir + src, or src relative to the plan
steps = plan["steps"]
if not steps: raise SystemExit("plan has no steps")
if not plan.get("clips"): raise SystemExit("plan has no clips")
OUT = os.path.join(fx.out_dir(sys.argv[1]), plan["out"])   # an existing name becomes the next free _vN at the end
mus = P(plan["music"]["path"])
if not os.path.exists(mus): raise SystemExit("music not found: " + mus)
m_start = float(plan["music"].get("start", 0))

# ---------------------------------------------------------------- beat timeline
intro_b, per_b, out_b, clip_b = (int(plan.get(k, d)) for k, d in (("intro_beats", 3), ("beats_per_step", 6), ("outro_beats", 7), ("beats_per_clip", 3)))
per_b, clip_b = max(1, per_b), max(1, clip_b)
if not plan.get("cta"): out_b = min(out_b, 3)
total_b = intro_b + per_b * len(steps) + out_b
bt = fx.beats(mus, m_start, total_b * 0.8 + 8)
step_s = float(np.median(np.diff(bt))) if len(bt) > 2 else 0.5
grid = [bt[0] - step_s * k for k in range(int(bt[0] / step_s), 0, -1)] + bt if bt else []
def beat_time(i):
    if i <= 0: return 0.0
    return grid[i] if i < len(grid) else (grid[-1] if grid else 0) + (i - len(grid) + 1) * step_s
STEP_T = [beat_time(intro_b + k * per_b) for k in range(len(steps) + 1)]   # STEP_T[N] = outro start (CTA)
DUR = beat_time(total_b); N = int(round(DUR * FPS))
CUTS = [0.0] + [beat_time(b) for b in range(clip_b, total_b, clip_b)] + [DUR]
CUTS = [c for i, c in enumerate(CUTS) if i == 0 or c - CUTS[i - 1] > 0.2]
print(f"beat {step_s:.3f}s  steps at {[round(x, 2) for x in STEP_T]}  dur {DUR:.2f}s  {len(CUTS) - 1} clip segments")

# ---------------------------------------------------------------- background grade
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
G = st["grade"]
VIG = np.repeat(np.clip(1 - G["vignette"] * (((_xx - W / 2) / W) ** 2 + ((_yy - H / 2) / H) ** 2) * 2.4, 0, 1)[..., None], 3, 2).astype(np.float32)
del _yy, _xx
def _grade_matrix():
    s, c, g, l = G["sat"], G["contrast"], G["gain"], G["lift"]; tint = np.float32(G["tint"])[::-1] / 255   # BGR
    D = np.full((3, 3), (1 - s) / 3, np.float32) + np.eye(3, dtype=np.float32) * s            # desaturate (mean luma)
    M = (D * c * g) * tint[:, None]; off = ((128 - 128 * c) * g + l) * tint
    return np.hstack([M, off[:, None]]).astype(np.float32)
GM = _grade_matrix()
_r = np.random.default_rng(7); GRAIN = []
for _ in range(6):   # a few precomputed grain fields (half-res noise upscaled), split into +/- parts for fast saturated adds
    n = cv2.resize(_r.normal(0, G.get("grain", 0), (H // 2, W // 2)).astype(np.float32), (W, H))
    GRAIN.append((np.repeat(np.clip(n, 0, 255).astype(np.uint8)[..., None], 3, 2), np.repeat(np.clip(-n, 0, 255).astype(np.uint8)[..., None], 3, 2)))
def grade(img, i=0):
    x = cv2.transform(img, GM)                                  # desat + contrast + gain + lift + cool tint in one pass
    if G.get("blur"): x = cv2.GaussianBlur(x, (0, 0), G["blur"])
    x = cv2.multiply(x, VIG, dtype=cv2.CV_8U)
    if G.get("grain"): gp, gn = GRAIN[i % len(GRAIN)]; x = cv2.subtract(cv2.add(x, gp), gn)
    return x

# ---------------------------------------------------------------- fonts with glyph fallback
# PIL has no font fallback: if any character of a text is missing from the style font (e.g. Hindi / Devanagari, check marks),
# the WHOLE text switches to the first fallback font in style.json that covers it (Nirmala UI covers Devanagari).
_CMAPS, _FB = {}, {}
def _split(spec):
    name, _, idx = spec.partition("#"); p = name if os.path.isabs(name) else (fx._index().get(os.path.basename(name).lower()) or name)
    return p, int(idx or 0)
def _cmap(p, idx):
    if (p, idx) not in _CMAPS:
        try:
            from fontTools.ttLib import TTFont
            _CMAPS[(p, idx)] = set(TTFont(p, fontNumber=idx, lazy=True).getBestCmap() or {})
        except Exception: _CMAPS[(p, idx)] = None    # unknown coverage -> treat as covering everything
    return _CMAPS[(p, idx)]
def _primary(kind):
    for f in st["fonts"][kind]:
        p, i = _split(f)
        if os.path.exists(p): return p, i
    return fx.find_font([f.partition("#")[0] for f in st["fonts"][kind]], kind), 0   # generic fallback (prints a warning)
def _need(text): return {ord(ch) for ch in text if not ch.isspace()}
def covers(spec, text):
    cm = _cmap(*spec); return cm is None or _need(text) <= cm
def font_for(kind, size, text):
    """-> (font, is_fallback)"""
    if covers(_primary(kind), text): return F(kind, size), False
    best, score = None, -1
    for spec in st.get("fallback", {}).get(kind, []):
        p, i = _split(spec)
        if not os.path.exists(p): continue
        cm = _cmap(p, i); sc = len(_need(text) & cm) if cm is not None else 10 ** 6
        if sc > score: best, score = (p, i), sc
        if covers((p, i), text): break
    if best is None: return F(kind, size), False
    k = (best, size)
    if k not in _FB: _FB[k] = ImageFont.truetype(best[0], size, index=best[1])
    if not covers(best, text): print(f"warning: no font in style.json covers every character of {text!r}; some may show as boxes")
    return _FB[k], True

# ---------------------------------------------------------------- drawing helpers
SS = 2   # supersampling for smooth rounded shapes
ELL = "…"
def rrect_img(w, h, r, fill):
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], r * SS, fill=fill)
    return im.resize((w, h), Image.LANCZOS)

def tracked(text, f, fill, track, plain=False):
    """letter-spaced text; plain=True (fallback fonts / complex scripts) draws the string in one go, no tracking"""
    a, d = f.getmetrics()
    if plain:
        im = Image.new("RGBA", (int(f.getlength(text)) + 8, a + d), (0, 0, 0, 0)); ImageDraw.Draw(im).text((2, 0), text, font=f, fill=fill + (255,))
        return im.crop(im.getbbox() or (0, 0, 1, 1))
    sp = f.size * track; ws = [f.getlength(ch) for ch in text]; tw = int(sum(ws) + sp * (len(text) - 1)) + 4
    im = Image.new("RGBA", (tw, a + d), (0, 0, 0, 0)); dr = ImageDraw.Draw(im); x = 0
    for ch, w_ in zip(text, ws): dr.text((x, 0), ch, font=f, fill=fill + (255,)); x += w_ + sp
    return im.crop(im.getbbox() or (0, 0, 1, 1))

def tracked_w(text, f, track, plain=False):
    return f.getlength(text) if plain else sum(f.getlength(ch) for ch in text) + f.size * track * (len(text) - 1)

def hard_break(word, f, maxw):
    """split a single word wider than maxw into hyphenated chunks"""
    out, cur = [], ""
    for ch in word:
        if cur and f.getlength(cur + ch + "-") > maxw: out.append(cur + "-"); cur = ch
        else: cur += ch
    return out + [cur]

def wrap_text(text, f, maxw):
    words = []
    for w in text.split(): words += hard_break(w, f, maxw) if f.getlength(w) > maxw else [w]
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w) if cur else w
        if cur and (f.getlength(t) > maxw or cur.endswith("-")): lines.append(cur); cur = w
        else: cur = t
    return lines + ([cur] if cur else [])

def ellipsize(s, f, maxw, wfn=None):
    wfn = wfn or f.getlength; s = s.rstrip(" -")
    while s and wfn(s + ELL) > maxw: s = s[:-1].rstrip(" -")
    return s + ELL

def wrap_runs(runs, f, maxw):
    """runs = [(word, colour[, arrow_len])] -> lines of runs, greedy by width (over-long words are hard-broken)"""
    exp = []
    for r in runs:
        if f.getlength(r[0]) > maxw and len(r) == 2: exp += [(p, r[1]) for p in hard_break(r[0], f, maxw)]
        else: exp.append(r)
    lines, cur, w = [], [], 0; sp = f.getlength(" ")
    for r in exp:
        ww = f.getlength(r[0])
        if cur and w + sp + ww > maxw: lines.append(cur); cur, w = [], 0
        w = w + (sp if cur else 0) + ww; cur.append(r)
    return lines + ([cur] if cur else [])

def sub_runs(text):
    parts = [p.strip() for p in text.replace("→", "->").split("->")]; runs = []
    for i, p in enumerate(parts):
        ws = p.split()
        if i and ws: runs.append(("→ " + ws[0], C["accent"], len("→ "))); ws = ws[1:]
        runs += [(w, C["sub"]) for w in ws]
    return runs

def balanced_two(text, f, track, plain):
    """best 2-line split of text at a word boundary (min of the wider line)"""
    ws = text.split()
    if len(ws) < 2: return [text]
    cands = [(" ".join(ws[:i]), " ".join(ws[i:])) for i in range(1, len(ws))]
    return list(min(cands, key=lambda c: max(tracked_w(c[0], f, track, plain), tracked_w(c[1], f, track, plain))))

def fit_pill_text(text, kind, size, min_size, track, maxw, fill):
    """1 line, shrinking to min_size; then 2 balanced lines; then 2 lines with an ellipsis. -> list of line images"""
    f, plain = font_for(kind, size, text)
    for s in range(size, min_size - 1, -2):
        f, plain = font_for(kind, s, text)
        if tracked_w(text, f, track, plain) <= maxw: return [tracked(text, f, fill, track, plain)]
    for s in range(size, min_size - 1, -2):
        f, plain = font_for(kind, s, text); ls = balanced_two(text, f, track, plain)
        if len(ls) == 2 and all(tracked_w(l, f, track, plain) <= maxw for l in ls): break
    else:
        f, plain = font_for(kind, min_size, text); ls = balanced_two(text, f, track, plain)
        ls = [l if tracked_w(l, f, track, plain) <= maxw else ellipsize(l, f, maxw, lambda x: tracked_w(x, f, track, plain)) for l in ls]
        print(f"warning: pill text too long, cut with an ellipsis: {text!r}")
    return [tracked(l, f, fill, track, plain) for l in ls]

def stack_lines(ims, gap):
    w = max(i.width for i in ims); h = sum(i.height for i in ims) + gap * (len(ims) - 1)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0)); y = 0
    for i in ims: out.alpha_composite(i, ((w - i.width) // 2, y)); y += i.height + gap
    return out

def header_img(text):
    dot = HD["dot_size"] if HD.get("dot") else 0; extra = dot + HD["dot_gap"] if dot else 0
    maxw = W * HD["max_w"] - 2 * HD["pad_x"] - extra
    t = stack_lines(fit_pill_text(text.upper(), "caps", HD["size"], HD["min_size"], HD["track"], maxw, C["pill_text"]), HD["line_gap"] + 8)
    single = F("caps", HD["size"]).getbbox("H")[3] - F("caps", HD["size"]).getbbox("H")[1]
    ph = max(HD["h"], int(t.height + (HD["h"] - single)))            # grows for 2 lines, same vertical padding
    w = int(t.width + 2 * HD["pad_x"] + extra); r = min(ph, HD["h"]) // 2
    pill = rrect_img(w, ph, r, C["pill_bg"] + (HD["alpha"],))
    rim = Image.new("RGBA", (w * SS, ph * SS), (0, 0, 0, 0))
    ImageDraw.Draw(rim).rounded_rectangle([1, 1, w * SS - 2, ph * SS - 2], r * SS, outline=(255, 255, 255, HD["rim_alpha"]), width=2 * SS)
    pill.alpha_composite(rim.resize(pill.size, Image.LANCZOS))
    x = HD["pad_x"]
    if dot:
        d = Image.new("RGBA", (dot * 4, dot * 4), (0, 0, 0, 0)); ImageDraw.Draw(d).ellipse([0, 0, dot * 4 - 1, dot * 4 - 1], fill=C["accent"] + (255,))
        pill.alpha_composite(d.resize((dot, dot), Image.LANCZOS), (x, (ph - dot) // 2)); x += extra
    pill.alpha_composite(t, (x, (ph - t.height) // 2))
    return pill

def cta_img(text):
    maxw = W * CT["max_w"] - 2 * CT["pad_x"]
    t = stack_lines(fit_pill_text(text, "bold", CT["size"], CT["min_size"], CT["track"], maxw, C["cta_text"]), CT["line_gap"] + 10)
    single = F("bold", CT["size"]).getbbox("Hg")[3] - F("bold", CT["size"]).getbbox("Hg")[1]
    ph = max(CT["h"], int(t.height + (CT["h"] - single))); w = int(t.width + 2 * CT["pad_x"]); r = min(ph, CT["h"]) // 2
    pill = rrect_img(w, ph, r, C["cta_bg"] + (255,))
    pill.alpha_composite(t, ((pill.width - t.width) // 2, (ph - t.height) // 2))
    pad = CT["shadow_blur"] * 2 + CT["shadow_dy"]; out = Image.new("RGBA", (pill.width + 2 * pad, pill.height + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0)); sh.paste(Image.new("RGBA", pill.size, (0, 0, 0, CT["shadow_alpha"])), (pad, pad + CT["shadow_dy"]), pill)
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(CT["shadow_blur"]))); out.alpha_composite(pill, (pad, pad))
    return out

def outlined_numeral(text, maxw):
    size = CD["numeral_size"]; sw = CD["numeral_stroke"]
    while True:
        f = F("numeral", size); bb = f.getbbox(text, stroke_width=sw)
        if bb[2] - bb[0] <= maxw or size < 80: break
        size = int(size * 0.92)
    w, h = bb[2] - bb[0] + 8, bb[3] - bb[1] + 8; pos = (4 - bb[0], 4 - bb[1])
    outer = Image.new("L", (w, h), 0); ImageDraw.Draw(outer).text(pos, text, font=f, fill=255, stroke_width=sw, stroke_fill=255)
    inner = Image.new("L", (w, h), 0); ImageDraw.Draw(inner).text(pos, text, font=f, fill=255)
    ring = np.clip(np.asarray(outer, np.int16) - np.asarray(inner, np.int16), 0, 255).astype(np.uint8)
    im = Image.new("RGBA", (w, h), C["accent"] + (0,)); im.putalpha(Image.fromarray(ring))
    return im

def fit_title(text, tw):
    """2 lines shrinking to title_min; then up to title_max_lines shrinking to title_min_3lines; then ellipsis. -> (font, lines)"""
    def ok(f, ls, n): return len(ls) <= n and all(f.getlength(l) <= tw + 1 for l in ls)
    for s in range(CD["title_size"], CD["title_min"] - 1, -2):
        f, _ = font_for("bold", s, text); ls = wrap_text(text, f, tw)
        if ok(f, ls, CD["title_lines"]) and not any(l.endswith("-") for l in ls): return f, ls
    for s in range(CD["title_min"], CD["title_min_3lines"] - 1, -2):
        f, _ = font_for("bold", s, text); ls = wrap_text(text, f, tw)
        if ok(f, ls, CD["title_max_lines"]): return f, ls
    n = CD["title_max_lines"]; ls = ls[:n]; ls[-1] = ellipsize(ls[-1], f, tw)
    print(f"warning: step title too long, cut with an ellipsis: {text!r}")
    return f, ls

def load_thumb(p, tw_, th):
    try: im = Image.open(p); im.load(); im = im.convert("RGBA")
    except Exception as e: print("warning: could not read step image", p, e); return None
    a = np.asarray(im.getchannel("A")); asp = im.width / max(im.height, 1); lo, hi = CD["thumb_contain_aspect"]
    if (a < 250).any() or not (lo <= asp <= hi):     # transparent PNG / logo or very wide banner -> contain on a soft panel
        box = Image.new("RGBA", (tw_, th), C["thumb_bg"] + (255,)); m = 12
        sc = min((tw_ - 2 * m) / im.width, (th - 2 * m) / im.height); fit = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.LANCZOS)
        box.alpha_composite(fit, ((tw_ - fit.width) // 2, (th - fit.height) // 2)); ti = box
    else:                                             # photo / (tall) screenshot -> cover-crop from the top
        bgr = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2BGR)
        ti = Image.fromarray(cv2.cvtColor(fx.cover(bgr, tw_, th, 0.5, 0.0), cv2.COLOR_BGR2RGB)).convert("RGBA")
    ti.putalpha(rrect_img(tw_, th, CD["thumb_radius"], (255, 255, 255, 255)).getchannel("A"))
    return ti

def card_img(k, step):
    w, h, r, nr, sw = CD["w"], CD["h"], CD["radius"], CD["notch_r"], CD["stub_w"]
    # shape mask (supersampled): rounded rect minus side notches and small notches where the divider meets the edges
    m = Image.new("L", (w * SS, h * SS), 0); d = ImageDraw.Draw(m)
    d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], r * SS, fill=255)
    for cx, cy, rr in ((0, h / 2, nr), (w, h / 2, nr), (sw, 0, nr * 0.62), (sw, h, nr * 0.62)):
        d.ellipse([(cx - rr) * SS, (cy - rr) * SS, (cx + rr) * SS, (cy + rr) * SS], fill=0)
    m = m.resize((w, h), Image.LANCZOS)
    card = Image.new("RGBA", (w, h), C["card"] + (255,)); dr = ImageDraw.Draw(card)
    dl, gap = CD["dash"]; y = nr * 0.62 + 14
    while y < h - nr * 0.62 - 14:
        dr.line([(sw, y), (sw, min(y + dl, h - nr * 0.62 - 14))], fill=C["dash"] + (255,), width=CD["dash_w"]); y += dl + gap
    num = outlined_numeral(str(k + 1), sw - 60)
    card.alpha_composite(num, (int(sw / 2 - num.width / 2), int(h / 2 - num.height / 2)))
    # right side: STEP 0k label, title, sub, optional thumbnail - centred vertically as a block
    x0 = sw + CD["pad_left"]; tw = w - x0 - CD["pad_right"]
    lab = tracked(f"{CD['label']} {k + 1:02d}", F("caps", CD["label_size"]), C["accent"], CD["label_track"])
    ft, tl = fit_title(step["title"], tw)
    ssize = CD["sub_size"]; sl = []; sub = step.get("sub") or ""
    while sub:   # prefer one line: shrink a little before wrapping
        fs, _ = font_for("text", ssize, sub.replace("->", " ").replace("→", " ")); sl = wrap_runs(sub_runs(sub), fs, tw)   # arrows use the style font
        if len(sl) == 1 or ssize <= CD["sub_min"]: break
        ssize -= 2
    if len(sl) > CD["sub_max_lines"]:                 # cut with an ellipsis instead of dropping words silently
        sl = sl[:CD["sub_max_lines"]]; last = list(sl[-1]); sp = fs.getlength(" ")
        while last and sum(fs.getlength(r[0]) for r in last) + sp * len(last) + fs.getlength(ELL) > tw: last.pop()
        sl[-1] = last + [(ELL, C["sub"])]
        print(f"warning: sub line of step {k + 1} too long for {CD['sub_max_lines']} lines, cut with an ellipsis")
    lh_t = int(ft.size * CD["title_leading"]); lh_s = int(ssize * CD["sub_leading"])
    text_block = lab.height + CD["gap_label"] + lh_t * len(tl) + (CD["gap_sub"] + lh_s * len(sl) if sl else 0)
    thumb = None
    if step.get("image"):
        room = h - 2 * CD["pad_y"] - text_block - CD["gap_thumb"]; th = int(min(CD["thumb_h"], room))
        if th >= CD["thumb_min_h"]: thumb = load_thumb(P(step["image"]), min(int(th * 16 / 9), tw), th)
        else: print(f"warning: no room for the image on card {k + 1} (text is too long); image skipped")
    block = text_block + (CD["gap_thumb"] + thumb.height if thumb else 0)
    y = int(h / 2 - block / 2)
    card.alpha_composite(lab, (x0, y)); y += lab.height + CD["gap_label"]
    for ln in tl:
        dr.text((x0, y), ln, font=ft, fill=C["ink"] + (255,), anchor="la"); y += lh_t
    if sl:
        y += CD["gap_sub"]; sp = fs.getlength(" ")
        for ln in sl:
            x = x0; base = y + fs.getmetrics()[0]                 # shared baseline: arrow (style font) + words (maybe fallback font)
            for r in ln:
                word, col = r[0], r[1]
                if len(r) > 2:   # "→ word": accent arrow, word in the sub colour
                    fa = F("text", ssize); dr.text((x, base), word[:r[2]], font=fa, fill=col + (255,), anchor="ls")
                    dr.text((x + fa.getlength(word[:r[2]]), base), word[r[2]:], font=fs, fill=C["sub"] + (255,), anchor="ls")
                else: dr.text((x, base), word, font=fs, fill=col + (255,), anchor="ls")
                x += fs.getlength(word) + sp
            y += lh_s
    if thumb:
        y += CD["gap_thumb"]; card.alpha_composite(thumb, (x0, y))
        ImageDraw.Draw(card).rounded_rectangle([x0, y, x0 + thumb.width - 1, y + thumb.height - 1], CD["thumb_radius"], outline=C["dash"] + (255,), width=2)
    card.putalpha(m)
    # soft shadow
    pad = CD["shadow_blur"] * 2 + CD["shadow_dy"]; out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0)); sh.paste(Image.new("RGBA", (w, h), (0, 0, 0, CD["shadow_alpha"])), (pad, pad + CD["shadow_dy"]), m)
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(CD["shadow_blur"]))); out.alpha_composite(card, (pad, pad))
    return out

def paste_xy(layer, im, cx, cy, sx=1.0, sy=1.0, rot=0.0, a=1.0):
    if a <= 0.01 or sx <= 0.02 or sy <= 0.02: return
    if abs(sx - 1) > 0.005 or abs(sy - 1) > 0.005: im = im.resize((max(1, int(im.width * sx)), max(1, int(im.height * sy))), Image.BICUBIC)
    if abs(rot) > 0.05: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if a < 0.999: im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    layer.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def dot_img(w, r, col, a):
    im = Image.new("RGBA", (w * 4, r * 8), (0, 0, 0, 0)); ImageDraw.Draw(im).rounded_rectangle([0, 0, w * 4 - 1, r * 8 - 1], r * 4, fill=col + (a,))
    return im.resize((w, r * 2), Image.LANCZOS)

# ---------------------------------------------------------------- pre-rendered elements
CARDS = [card_img(k, s) for k, s in enumerate(steps)]
HEADER = header_img(plan["header"]) if plan.get("header") else None
CTA = cta_img(plan["cta"]) if plan.get("cta") else None
CY = H * CD["y"]; DOTS_Y = CY + CD["h"] / 2 + DT["y_gap"]; CTA_Y = DOTS_Y + CT["y_gap"] + (CTA.height - CT["h"] - 2 * (CT["shadow_blur"] * 2 + CT["shadow_dy"])) / 2 if CTA else 0
DL = AN["in_delay_s"]

def settle(t): return AN["settle_px"] * fx.ease_io((t - STEP_T[-1]) / AN["settle_s"]) if (CTA and t > STEP_T[-1]) else 0
def cta_bob(lt): return round(math.sin(max(lt - CT["bounce_s"], 0) * CT["bob_speed"]) * CT["bob_px"]) * (lt > CT["bounce_s"])

def overlay(t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if HEADER:
        p = fx.ease_out(t / AN["intro_header_s"]); paste_xy(lay, HEADER, W / 2, H * HD["y"] - (1 - p) * AN["header_slide_px"], 1, 1, 0, p)
    n = len(steps)
    for k in range(n):
        s0 = STEP_T[k] + (DL if k else 0)                       # incoming card waits a moment so the old one is mostly gone
        if t < s0: continue
        if k < n - 1 and t > STEP_T[k + 1] + AN["out_s"]: continue
        pi = fx.clamp01((t - s0) / AN["in_s"]); sx = fx.back_out(pi, AN["in_back"]); a = fx.clamp01(pi * 2.5)
        x = W / 2 + (1 - fx.ease_out(pi)) * AN["slide_px"]; y = CY; rot = (1 - fx.ease_out(pi)) * AN["in_tilt"]
        sy = AN["in_squash"] + (1 - AN["in_squash"]) * fx.ease_out(pi)
        if k < n - 1 and t > STEP_T[k + 1]:                     # exit: slide left, tilt, fade out fast
            po = fx.clamp01((t - STEP_T[k + 1]) / AN["out_s"]); e = po * po
            x -= e * W * 0.95; rot += e * AN["exit_tilt"]; a *= (1 - po) ** AN["out_fade_pow"]; y += e * AN["exit_drop"]
        if k == n - 1: y -= settle(t)                           # outro: last card eases up a little for the CTA
        paste_xy(lay, CARDS[k], x, y, max(sx, 0.02), sy, rot, a)
    # progress dots
    if t >= STEP_T[0]:
        cur = max(k for k in range(n) if t >= STEP_T[k]); pa = fx.ease_out((t - STEP_T[0]) / DT["grow_s"])
        grow = fx.ease_out((t - STEP_T[cur]) / DT["grow_s"]); done = t >= STEP_T[n]
        ws = [int(2 * DT["r"] + (DT["active_w"] - 2 * DT["r"]) * (grow if k == cur and not done else 0)) for k in range(n)]
        tot = sum(ws) + DT["gap"] * (n - 1); x = W / 2 - tot / 2; dy = -settle(t)
        for k in range(n):
            col, al = (C["accent"], 255) if (k == cur or done) else (C["dot_off"], DT["alpha_done"] if k < cur else DT["alpha_off"])
            im = dot_img(ws[k], DT["r"], col, al); paste_xy(lay, im, x + ws[k] / 2, DOTS_Y + dy, 1, 1, 0, pa); x += ws[k] + DT["gap"]
    if CTA and t >= STEP_T[n] + CT["delay_s"]:
        lt = t - STEP_T[n] - CT["delay_s"]; p = fx.clamp01(lt / CT["bounce_s"])
        sc = CT["scale_from"] + (1 - CT["scale_from"]) * fx.back_out(p, CT["back"])
        paste_xy(lay, CTA, W / 2, CTA_Y - AN["settle_px"] + cta_bob(lt), sc, sc, 0, fx.clamp01(p * 3))
    return lay

_OV = {}
def static_key(t):
    """overlay is identical between animations: cache it per step (and per whole-pixel CTA bob)"""
    if t < AN["intro_header_s"] + 0.05: return None
    busy = max(DL + AN["in_s"] + 0.1, AN["out_s"], DT["grow_s"] + 0.02)
    for k, s0 in enumerate(STEP_T):
        if s0 - 0.01 <= t <= s0 + busy + (max(AN["settle_s"], CT["delay_s"] + CT["bounce_s"]) + 0.1 if k == len(steps) else 0): return None
    if t < STEP_T[0]: return ("intro",)
    cur = max(k for k in range(len(steps) + 1) if t >= STEP_T[k])
    if cur == len(steps) and CTA: return ("cta", cta_bob(t - STEP_T[cur] - CT["delay_s"]))
    return ("step", cur)
def overlay_parts(t):
    key = static_key(t)
    if key is not None and key in _OV: return _OV[key]
    lay = overlay(t); bb = lay.getbbox(); part = None
    if bb:
        a = np.asarray(lay.crop(bb), np.float32); al = a[..., 3:4] / 255; part = (bb, 1 - al, a[..., 2::-1] * al)
    if key is not None: _OV[key] = part
    return part

# ---------------------------------------------------------------- clips (length-aware so short / repeated clips never run out)
_DUR = {}
def clip_dur(path):
    if path not in _DUR:
        try: _DUR[path] = fx.duration(path)
        except Exception: _DUR[path] = 1e9; print("warning: could not probe", path)
    return _DUR[path]

def clip_of(i):
    """-> (path, start, cx) for background segment i. Repeats start later to show new moments, wrapped inside the clip."""
    c = plan["clips"][i % len(plan["clips"])]; rep = i // len(plan["clips"])
    path = SRC(c["src"]); ss = max(0.0, float(c.get("ss", 0))); seg = CUTS[i + 1] - CUTS[i]
    dur = clip_dur(path) - 0.1; off = rep * clip_b * step_s; room = dur - ss - seg
    if room > 0.05: start = ss + (off % room)
    else: start = max(0.0, min(ss, dur - seg))                # clip shorter than ss + segment: use its last part
    return path, start, float(c.get("cx", 0.5))

def read_safe(path, start, n, cx):
    for s in (start, max(0.0, clip_dur(path) - n / FPS - 0.2), 0.0):
        try: return fx.read_clip(path, s, n, W, H, FPS, 1.0, cx)
        except RuntimeError: print(f"warning: no frames from {os.path.basename(path)} at {s:.2f}s, retrying")
    raise RuntimeError("could not read any frames from " + path)

def finish(bg, t, seg_t0, seg_t1):
    z = 1 + G["push"] * (t - seg_t0) / max(seg_t1 - seg_t0, 1e-3)
    img = grade(fx.zoom(bg, z), int(t * FPS))
    part = overlay_parts(t)                                    # composite only the area that has graphics
    if part:
        (x0, y0, x1, y1), inv, pre = part; img[y0:y1, x0:x1] = (img[y0:y1, x0:x1] * inv + pre).astype(np.uint8)
    ef = AN["end_fade_s"]
    if t > DUR - ef: img = (img * (1 - fx.clamp01((t - (DUR - ef)) / ef) * AN["end_fade_amt"])).astype(np.uint8)
    return img

# ---------------------------------------------------------------- preview
if PREVIEW:
    n = len(steps)
    def card_t(k): return STEP_T[k] + (STEP_T[k + 1] - STEP_T[k]) * 0.6
    must = [0.6 * STEP_T[0] + 0.3, card_t(0)]                       # intro, first card
    if n > 1: must += [STEP_T[1] + DL + 0.08, card_t(n - 1)]          # mid-transition, last card
    if CTA: must.append(min(DUR - 0.2, STEP_T[n] + CT["delay_s"] + CT["bounce_s"] + 0.6))
    middle = list(range(1, n - 1)); room = max(0, 8 - len(must))
    if len(middle) > room: middle = [middle[round(j * (len(middle) - 1) / max(room - 1, 1))] for j in range(room)] if room else []
    ts = sorted(set(round(x, 3) for x in must + [card_t(k) for k in middle])); shots = []
    for t in ts:
        si = max(i for i in range(len(CUTS) - 1) if CUTS[i] <= t); path, ss, cx = clip_of(si)
        bg = read_safe(path, ss + (t - CUTS[si]), 1, cx)[0]
        shots.append(finish(bg, t, CUTS[si], CUTS[si + 1]))
    fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 4, [f"{t:.1f}s" for t in ts]); print("preview written", os.path.join(OUTD, "preview_sheet.jpg")); sys.exit()

# ---------------------------------------------------------------- render
tmp = os.path.join(OUTD, "_video_roadmap.mp4"); enc = fx.Encoder(tmp, W, H, FPS); fi = 0
for si in range(len(CUTS) - 1):
    a, b = int(round(CUTS[si] * FPS)), int(round(CUTS[si + 1] * FPS)) if si < len(CUTS) - 2 else N
    if b <= a: continue
    path, ss, cx = clip_of(si); fr = read_safe(path, ss, b - a, cx)
    for j in range(b - a): enc.write(finish(fr[j], (a + j) / FPS, CUTS[si], CUTS[si + 1])); fi += 1
    print(f"segment {si} {os.path.basename(path)} @{ss:.2f}s {b - a}f", flush=True)
enc.close()

mix = fx.Mix(DUR); mix.music(mus, m_start, st["music_db"], 0.05, 1.0)
sfx = {k: fx.load_audio(P(v)) for k, v in st["sfx"].items()}; db = st["sfx_db"]
for k in range(len(steps)):
    mix.add(sfx["click"], STEP_T[k] + (DL if k else 0), db["click"])
    if k: mix.add(sfx["whoosh"], STEP_T[k] - 0.05, db["whoosh"])
if CTA: mix.add(sfx["pop"], STEP_T[len(steps)] + CT["delay_s"], db["pop"])
OUT = fx.free_path(OUT); mix.mux(tmp, OUT, st["lufs"]); print("wrote", OUT)
