"""Editorial serif look (9:16) for an already-cut talking-head take + its voice. Every beat is anchored to a spoken word.

  Full-frame take with a soft warm grade; captions mix small sans words with big italic serif key words on one baseline;
  black dot-pill labels, tilted photo cards, big bold punch words, optional two-line header.

Usage: python scripts/looks.py PLAN.json [--preview] [--style FILE]
  Renders go to out/ beside the plan (or $REEL_OUT). The design is read from style.json in the skill folder."""
import json, math, os, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

if len(sys.argv) < 2: raise SystemExit("usage: python scripts/looks.py PLAN.json [--preview] [--style FILE]")
PLAN_PATH = sys.argv[1]; plan = json.load(open(PLAN_PATH, encoding="utf-8")); PREVIEW = "--preview" in sys.argv
LOOK = plan.get("look", "editorial")
if LOOK != "editorial": raise SystemExit('this skill renders the "editorial" look only (plan "look": "' + str(LOOK) + '")')
STYLE = sys.argv[sys.argv.index("--style") + 1] if "--style" in sys.argv else "style.json"
st = json.load(open(STYLE if os.path.isabs(STYLE) or os.path.exists(STYLE) else os.path.join(HERE, STYLE), encoding="utf-8"))
OUTD = os.path.dirname(os.path.join(fx.out_dir(PLAN_PATH), plan["out"])); os.makedirs(OUTD, exist_ok=True)
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"]); C = {k: tuple(v) for k, v in st["colors"].items()}
P = fx.resolver(PLAN_PATH)
voice = P(plan["voice"]); DUR = float(plan.get("seconds") or fx.duration(voice)); N = int(DUR * FPS)
words = fx.transcribe(voice, os.path.join(OUTD, "words.json")); order = [fx.norm(w["w"]) for w in words]
accent = {fx.norm(w) for w in plan.get("accent", [])}
face = plan.get("face", {}); fcx, fcy, fh = face.get("cx", 0.5) * W, face.get("cy", 0.42) * H, face.get("h", 0.3) * H

# ---------------------------------------------------------------- beats on spoken words
events = plan.get("events", [])
for e in events:
    n = fx.norm(e["at"]); hits = [k for k, x in enumerate(order) if x == n]; nth = int(e.get("nth", 1))
    if len(hits) < nth: raise SystemExit(f'"{e["at"]}" is said {len(hits)} time(s) in the voice, not {nth}')
    e["t0"] = words[hits[nth - 1]]["t0"] + e.get("offset", 0)
    e["t1"] = e["t0"] + float(e.get("dur") or st.get("dur", {}).get(e["type"], 2.0))
events.sort(key=lambda e: e["t0"])
print([(e["type"], round(e["t0"], 2)) for e in events])
of = lambda kind: [e for e in events if e["type"] == kind]
active = lambda kind, t: [e for e in events if e["type"] == kind and e["t0"] <= t < e["t1"]]

# ---------------------------------------------------------------- caption phrases + key word
groups, cur = [], []
for w in words:
    cur.append(w)
    if len(cur) >= st["caption"]["max_words"] or w["w"].endswith((".", ",", "?", "!")): groups.append(cur); cur = []
if cur: groups.append(cur)
STOP = set("a an the and or but so to of in on at for with as is are was were be been am i you he she it we they me my your our "
           "his her its their this that these those here there do did does have has had not no just than then from by up out over "
           "into about if when what who how all very really also".split())
def keys_of(g):
    """accent words in the phrase; if none, a number first, else the longest non-filler word"""
    k = [w for w in g if fx.norm(w["w"]) in accent]
    if k: return k
    cand = [w for w in g if fx.norm(w["w"]) and fx.norm(w["w"]) not in STOP]
    if not cand: return [g[-1]]
    num = [w for w in cand if any(ch.isdigit() for ch in w["w"])]
    return [num[0] if num else max(cand, key=lambda w: len(fx.norm(w["w"])))]
group_at = lambda t: next((g for g in groups if g[0]["t0"] - 0.05 <= t <= g[-1]["t1"] + 0.25), None)
word_a = lambda w, t, d=0.16: fx.ease_out((t - w["t0"] + 0.05) / d)

# ---------------------------------------------------------------- shared drawing helpers
def grad_text(text, font, top, bot, glow=None, glow_px=14, glow_gain=1.6):
    bb = font.getbbox(text); pad = glow_px * 2 + 10; w, h = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).text((pad - bb[0], pad - bb[1]), text, font=font, fill=255)
    g = np.linspace(0, 1, h)[:, None, None]; col = np.broadcast_to(np.array(top) * (1 - g) + np.array(bot) * g, (h, w, 3))
    im = Image.fromarray(np.dstack([col, np.asarray(m)]).astype(np.uint8), "RGBA")
    if not glow: return im
    gl = Image.new("RGBA", (w, h), glow + (0,)); gl.putalpha(m.filter(ImageFilter.GaussianBlur(glow_px)).point(lambda v: min(255, int(v * glow_gain))))
    gl.alpha_composite(im); return gl

def rounded_mask(w, h, r):
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], r, fill=255)
    return np.asarray(m, np.float32)[..., None] / 255

def circle_mask(d):
    m = Image.new("L", (d * 2, d * 2), 0); ImageDraw.Draw(m).ellipse([2, 2, d * 2 - 3, d * 2 - 3], fill=255)
    return np.asarray(m.resize((d, d), Image.LANCZOS), np.float32)[..., None] / 255

def face_square(f, side, up=0.0):
    s = int(side); x0 = int(min(max(fcx - s / 2, 0), W - s)); y0 = int(min(max(fcy - up * fh - s / 2, 0), H - s))
    return f[y0:y0 + s, x0:x0 + s]

def put(dst, src, x, y, m=None):
    """paste BGR src (optionally with float mask HxWx1) into dst at x,y, clipped to the frame"""
    h, w = src.shape[:2]; x0, y0 = max(x, 0), max(y, 0); x1, y1 = min(x + w, dst.shape[1]), min(y + h, dst.shape[0])
    if x1 <= x0 or y1 <= y0: return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x]
    if m is None: dst[y0:y1, x0:x1] = s; return
    mm = m[y0 - y:y1 - y, x0 - x:x1 - x]; d = dst[y0:y1, x0:x1].astype(np.float32)
    dst[y0:y1, x0:x1] = (d * (1 - mm) + s * mm).astype(np.uint8)

def load_rgba(path):
    im = Image.open(path); im.load(); return im.convert("RGBA")

def bgr_image(path):
    a = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    if a is None: raise SystemExit("cannot read image " + path)
    return a

def fit(img, w, h):   # contain-fit BGR image into w x h on black
    ih, iw = img.shape[:2]; s = min(w / iw, h / ih); r = cv2.resize(img, (max(1, int(iw * s)), max(1, int(ih * s))), interpolation=cv2.INTER_AREA)
    out = np.zeros((h, w, 3), np.uint8); put(out, r, (w - r.shape[1]) // 2, (h - r.shape[0]) // 2); return out

def wrap(text, font, maxw):
    lines, cur = [], ""
    for wd in text.split():
        t = (cur + " " + wd).strip()
        if cur and font.getlength(t.replace("*", "")) > maxw: lines.append(cur); cur = wd
        else: cur = t
    return lines + ([cur] if cur else [])

# ================================================================ EDITORIAL
if LOOK == "editorial":
    GR = st["grade"]; ACC = C.get(plan.get("accent_color") or st["accent_default"], C["cream"])
    def grade(f):
        x = f.astype(np.float32); x = (x - 128) * GR["contrast"] + 128 + GR["lift"]
        g = x.mean(2, keepdims=True); x = g + (x - g) * GR["sat"]; x[..., 2] *= GR["warm"]; x[..., 0] /= GR["warm"]
        return np.clip(x, 0, 255).astype(np.uint8)
    CP = st["caption"]; BH = 600; BAND_Y = int(CP["y"] - BH / 2)
    _r = np.arange(H, dtype=np.float32); SOFT = (1 - CP["band"] * np.exp(-((_r - CP["y"]) / 170.0) ** 2))[:, None, None]   # darker rows behind captions
    def tokens(g, t):
        keys = keys_of(g); out = []
        for w in g:
            big = w in keys; s = w["w"].strip(",") if big else w["w"]
            out.append((s, F("serif", CP["big"]) if big else F("sans", CP["small"]), ACC if big else C["white"], big, w))
        return out
    def layout(toks, maxw):
        lines, cur, cw = [], [], 0
        for tk in toks:
            wd = tk[1].getlength(tk[0])
            if cur and cw + F("sans", CP["small"]).getlength(" ") + wd > maxw: lines.append(cur); cur, cw = [], 0
            cw += (F("sans", CP["small"]).getlength(" ") if cur else 0) + wd; cur.append(tk)
        return lines + ([cur] if cur else [])
    def caption_band(t):
        g = group_at(t)
        if not g: return None
        band = Image.new("RGBA", (W, BH), (0, 0, 0, 0)); sh = Image.new("RGBA", (W, BH), (0, 0, 0, 0))
        db, ds = ImageDraw.Draw(band), ImageDraw.Draw(sh); sp = F("sans", CP["small"]).getlength(" ")
        lines = layout(tokens(g, t), CP["width"]); asc = [max(tk[1].getmetrics()[0] for tk in ln) for ln in lines]
        des = [max(tk[1].getmetrics()[1] for tk in ln) for ln in lines]; total = sum(asc) + sum(des) + CP["line_gap"] * (len(lines) - 1)
        y = BH / 2 - total / 2
        for ln, a_, d_ in zip(lines, asc, des):
            base = y + a_; lw = sum(tk[1].getlength(tk[0]) for tk in ln) + sp * (len(ln) - 1); x = W / 2 - lw / 2
            for s, font, col, big, w in ln:
                a = word_a(w, t, 0.22 if big else 0.14)
                if a > 0:
                    dy = (1 - a) * (16 if big else 8)
                    db.text((x, base + dy), s, font=font, fill=col + (int(255 * a),), anchor="ls")
                    ds.text((x + 2, base + dy + 4), s, font=font, fill=(0, 0, 0, int(200 * a)), anchor="ls")
                x += font.getlength(s) + sp
            y += a_ + d_ + CP["line_gap"]
        out = sh.filter(ImageFilter.GaussianBlur(7)); out.alpha_composite(band); return out
    # optional two-line header "italic line | BOLD LINE": colour picked from the brightness behind it
    HEAD = None; HD = st["header"]
    def make_header(first):
        hdr = plan.get("header") or []
        if not hdr: return None
        lum = float(first[int(HD["y"] - 80):int(HD["y"] + 120), 100:W - 100].mean())
        col = C["ink"] if lum > 150 else C["white"]; im = Image.new("RGBA", (W, 420), (0, 0, 0, 0)); d = ImageDraw.Draw(im); y = 60
        for k, line in enumerate(hdr[:2]):
            f = F("head_i", HD["italic"]) if k == 0 else F("head_b", HD["bold"]); s = line if k == 0 else line.upper()
            while f.getlength(s) > W - 140 and f.size > 30: f = F("head_i" if k == 0 else "head_b", f.size - 4)
            if col == C["white"]: d.text((W / 2 + 2, y + 3), s, font=f, fill=(0, 0, 0, 120), anchor="ma")
            d.text((W / 2, y), s, font=f, fill=col + (255,), anchor="ma"); y += f.size * 1.08
        return im
    # labels: black pill + white dot
    LB = st["label"]
    for e in of("label"):
        fl = F("pill", LB["size"]); w = int(fl.getlength(e["text"]) + 110); h = int(LB["size"] * 1.9)
        im = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([10, 10, w + 10, h + 10], h // 2, fill=C["pill"] + (235,))
        d.ellipse([40, 10 + h / 2 - 9, 58, 10 + h / 2 + 9], fill=C["white"] + (255,))
        d.text((76, 10 + h / 2), e["text"], font=fl, fill=C["white"] + (255,), anchor="lm"); e["im"] = im
    # photo cards: white border, rounded, soft shadow
    CD = st["card"]; CARD_H = int(max(CD["min_h"], min(CD["max_h"], fcy - fh * 0.62 - CD["top"])))   # cards live above the head
    CARD_Y = CD["top"] + CARD_H / 2 + 20
    for k, e in enumerate(of("card")):
        im = load_rgba(P(e["src"])); s = min(CD["max_w"] / im.width, (CARD_H - 2 * CD["border"]) / im.height); im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
        e["side"] = -1 if k % 2 else 1
        b = CD["border"]; w, h = im.width + 2 * b, im.height + 2 * b; card = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0))
        shd = Image.new("L", card.size, 0); ImageDraw.Draw(shd).rounded_rectangle([40, 52, 40 + w, 52 + h], 26, fill=150)
        card.putalpha(shd.filter(ImageFilter.GaussianBlur(16))); fr = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(fr).rounded_rectangle([0, 0, w - 1, h - 1], 24, fill=(255, 255, 255, 255))
        m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], 14, fill=255)
        fr.paste(im.convert("RGB"), (b, b), m); card.alpha_composite(fr, (40, 40)); e["im"] = card
    LABEL_Y = min(LB["y"], fcy - fh * 0.66)          # just above the head, never on it
    PU = st["punch"]
    for e in of("punch"):
        fb = F("bold", PU["size"]); s = e["text"].upper()
        while fb.getlength(s) > W - 100 and fb.size > 80: fb = F("bold", fb.size - 8)
        e["im"] = fx.text_img(s, fb, ACC if plan.get("punch_accent", True) else C["white"], shadow=(0, 0, 0), glow_px=12)

    def skip(i):
        global HEAD
        f = SRC.next()
        if i == 0: HEAD = make_header(grade(f))

    def frame(i):
        global HEAD
        t = i / FPS; f = SRC.next(); img = grade(f)
        if i == 0: HEAD = make_header(img)
        if active("punch", t): img = (img * 0.82).astype(np.uint8)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        pk = max([min(fx.clamp01((t - e["t0"]) / 0.1), fx.clamp01((e["t1"] - t) / 0.18)) for e in active("punch", t) + active("card", t)] + [0])
        if HEAD is not None: fx.paste(lay, HEAD, W / 2, HD["y"] + 150, 1, 0, fx.ease_out(t / 0.5) * (1 - pk))
        for e in active("label", t):
            lt = t - e["t0"]; p = fx.back_out(lt / 0.3); a = min(fx.clamp01(lt / 0.1), fx.clamp01((e["t1"] - t) / 0.2))
            fx.paste(lay, e["im"], W / 2, LABEL_Y + (1 - min(p, 1)) * 20, 0.7 + 0.3 * p, 0, a)
        for e in active("card", t):
            lt = t - e["t0"]; p = fx.ease_out(lt / 0.45); out = fx.clamp01((e["t1"] - t) / 0.25)
            x = W / 2 + e["side"] * (1 - p) * 700; y = CARD_Y - (1 - out) * 40
            fx.paste(lay, e["im"], x, y, 1, e["side"] * (CD["rot"] + (1 - p) * 8), min(p * 1.5, 1) * out)
        for e in active("punch", t):
            lt = t - e["t0"]; sc = 1.18 - 0.18 * fx.back_out(lt / 0.3); a = min(fx.clamp01(lt / 0.08), fx.clamp01((e["t1"] - t) / 0.18))
            fx.paste(lay, e["im"], W / 2, H * PU["y"], sc, 0, a)
        band = caption_band(t)
        if band is not None:
            lay.alpha_composite(band, (0, BAND_Y)); y0, y1 = int(CP["y"] - 420), int(CP["y"] + 420)
            img[y0:y1] = (img[y0:y1] * SOFT[y0:y1]).astype(np.uint8)
        return fx.composite(img, lay)

else:
    raise SystemExit("unknown look: " + LOOK)

# ---------------------------------------------------------------- preview sheet or full render
SRC = fx.Stream(P(plan["video"]), W, H, FPS)
if PREVIEW:
    want = sorted({round(min(e["t0"] + 0.6, DUR - 0.1), 2) for e in events} | {0.8, round(DUR * 0.95, 2)} |
                  ({round(DUR - st["end"]["secs"] + 0.9, 2)} if LOOK == "glow" and plan.get("end_word") else set()))[:10]; shots = []
    want_i = {min(N - 1, int(round(x * FPS))) for x in want}
    for i in range(N):
        if i in want_i: shots.append(frame(i))
        else: skip(i)
        if i >= max(want_i): break
    fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 4); print("preview", len(shots), "frames"); sys.exit()
tmp = os.path.join(OUTD, "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for i in range(N): enc.write(frame(i))
enc.close(); SRC.close()
mix = fx.Mix(DUR); mix.add(fx.load_audio(voice), 0, -1)
if plan.get("music"): mix.music(P(plan["music"]["path"]), plan["music"]["start"], plan["music"]["db"])
SFX = st["sfx"]
for e in events:
    name = st["sfx_for"].get(e["type"])
    if name: mix.add(fx.load_audio(P(SFX[name])), e["t0"] - 0.03, st["sfx_db"] + (st.get("sfx_trim", {}).get(name, 0)))
if LOOK == "glow" and plan.get("end_word"): mix.add(fx.load_audio(P(SFX["shimmer"])), DUR - st["end"]["secs"], st["sfx_db"] - 4)
out = fx.free_path(os.path.join(fx.out_dir(PLAN_PATH), plan["out"])); mix.mux(tmp, out, st["lufs"]); print("wrote", out)
