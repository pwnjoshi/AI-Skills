"""Headline frame look (9:16) for an already-cut talking-head take + its voice. Every beat is anchored to a spoken word.

  Black frame: fixed bold title on top, rounded video window, numbered checklist pills stacking inside
  the window, word captions below with yellow key words, optional screen cut-aways inside the window.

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
LOOK = plan.get("look", "headline")
if LOOK != "headline": raise SystemExit('this skill renders the "headline" look only (plan "look": "' + str(LOOK) + '")')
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

# ================================================================ HEADLINE
if LOOK == "headline":
    WN = st["window"]; WX, WY, WW, WH = WN["x"], WN["y"], WN["w"], WN["h"]; WMASK = rounded_mask(WW, WH, WN["r"])
    BG = np.empty((H, W, 3), np.uint8); BG[:] = C["bg"][::-1]
    # title layer: "*word*" marks yellow words; shrinks until it fits the lines allowed
    TITLE = Image.new("RGBA", (W, H), (0, 0, 0, 0)); td = ImageDraw.Draw(TITLE); T = st["title"]
    if plan.get("title"):
        size = T["size"]
        while True:
            ft = F("title", size); lines = wrap(plan["title"], ft, W - 120)
            if len(lines) <= T["max_lines"] or size <= 48: break
            size -= 4
        lh = int(size * 1.12); y = T["y"] - lh * len(lines) / 2
        for ln in lines:
            toks = ln.split(); sp = ft.getlength(" "); x = W / 2 - (sum(ft.getlength(s.replace("*", "")) for s in toks) + sp * (len(toks) - 1)) / 2
            hot = False
            for s in toks:
                if s.startswith("*"): hot = True
                col = C["yellow"] if hot else C["white"]; txt = s.replace("*", "")
                td.text((x, y), txt, font=ft, fill=col + (255,)); x += ft.getlength(txt) + sp
                if s.endswith("*"): hot = False
            y += lh
    if plan.get("kicker"):
        fk = F("kicker", 38); k = plan["kicker"]; td.text((W / 2 - fk.getlength(k) / 2, T["y"] - T["size"] * 1.55), k, font=fk, fill=C["grey"] + (255,))
    # window frame line
    FRAME = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(FRAME).rounded_rectangle([WX - 3, WY - 3, WX + WW + 2, WY + WH + 2], WN["r"] + 3, outline=C["line"] + (255,), width=3)
    # checklist pills: numbered in spoken order, stacked top-down in a block that ends just above the window's bottom edge
    PL = st["pill"]; pills = of("pill")
    for k, e in enumerate(pills):
        fp = F("pill", PL["size"]); fn = F("num", int(PL["size"] * 0.95)); h = PL["h"]; lab = e["text"]
        while fp.getlength(lab) > WW - 2 * PL["inset"] - h - 60 and fp.size > 26: fp = F("pill", fp.size - 2)
        w = int(h + 28 + fp.getlength(lab) + 34)
        im = Image.new("RGBA", (w + 16, h + 16), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([6, 10, w + 6, h + 10], h // 2, fill=(0, 0, 0, 110))
        d.rounded_rectangle([2, 2, w + 2, h + 2], h // 2, fill=C["yellow"] + (255,))
        d.ellipse([10, 10, h - 6, h - 6], fill=C["ink"] + (255,)); num = str(k + 1)
        d.text((10 + (h - 16) / 2 - fn.getlength(num) / 2, 10 + (h - 16) / 2), num, font=fn, fill=C["yellow"] + (255,), anchor="lm")
        d.text((h + 22, 2 + h / 2), lab, font=fp, fill=C["ink"] + (255,), anchor="lm")
        e["im"] = im; e["t1"] = DUR + 1
    ztop = WY + WH - PL["inset"] - len(pills) * (PL["h"] + PL["gap"])
    for k, e in enumerate(pills): e["xy"] = (WX + PL["inset"], ztop + k * (PL["h"] + PL["gap"]))
    # screen cut-aways (one screenshot or screen recording, continued across cut-aways)
    SCR = plan.get("screen"); scr_img = scr_stream = None
    if SCR and of("screen"):
        SCR = P(SCR)
        if SCR.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            a = bgr_image(SCR); scr_img = cv2.resize(a, (WW, int(a.shape[0] * WW / a.shape[1])), interpolation=cv2.INTER_AREA)
        else:
            sw, sh = [int(v) for v in subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                                       "-of", "csv=p=0", SCR], capture_output=True, text=True).stdout.strip().split(",")[:2]]
            scr_h = min(WH, int(WW * sh / sw) // 2 * 2); scr_stream = fx.Stream(SCR, WW, scr_h, FPS)
    BUB = 230; BMASK = circle_mask(BUB)

    def win_face(f):
        zw = int(W / WN.get("zoom", 1.0)); zh = int(zw * WH / WW)
        x0 = int(min(max(fcx - zw / 2, 0), W - zw)); y0 = int(min(max(fcy + fh * 0.12 - zh / 2, 0), H - zh))
        return cv2.resize(f[y0:y0 + zh, x0:x0 + zw], (WW, WH), interpolation=cv2.INTER_AREA)

    def win_screen(e, t):
        if scr_img is not None:
            if scr_img.shape[0] <= WH: return fit(scr_img, WW, WH)
            p = fx.ease_io((t - e["t0"] - 0.3) / max(0.5, e["t1"] - e["t0"] - 0.6)); total = sum(x["t1"] - x["t0"] for x in of("screen"))
            before = sum(x["t1"] - x["t0"] for x in of("screen") if x["t0"] < e["t0"]); q = (before + p * (e["t1"] - e["t0"])) / total
            y = int(q * (scr_img.shape[0] - WH)); return scr_img[y:y + WH]
        fr = scr_stream.next(); out = np.zeros((WH, WW, 3), np.uint8)
        if fr is not None: put(out, fr, 0, (WH - fr.shape[0]) // 2)
        return out

    def skip(i):
        SRC.next()
        if scr_stream is not None and active("screen", i / FPS): scr_stream.next()

    def frame(i):
        t = i / FPS; f = SRC.next(); img = BG.copy(); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        win = win_face(f); se = active("screen", t)
        if se and (scr_img is not None or scr_stream is not None):
            e = se[0]; lt = t - e["t0"]; k = min(fx.ease_out(lt / 0.2), fx.ease_out((e["t1"] - t) / 0.2))
            sc = win_screen(e, t); win = (win * (1 - k) + sc * k).astype(np.uint8)
            if k > 0.5:   # speaker stays present in a round bubble
                b = cv2.resize(face_square(f, fh * 1.35), (BUB, BUB), interpolation=cv2.INTER_AREA); bx, by = WW - BUB - 26, 26
                put(win, b, bx, by, BMASK)
                cv2.circle(win, (bx + BUB // 2, by + BUB // 2), BUB // 2, C["yellow"][::-1], 7, cv2.LINE_AA)
        put(img, win, WX, WY, WMASK)
        a0 = fx.ease_out(t / 0.35)
        if a0 >= 1: lay.alpha_composite(TITLE)
        else: fx.paste(lay, TITLE, W / 2, H / 2 + (1 - a0) * 24, 1, 0, a0)
        lay.alpha_composite(FRAME)
        for k, e in enumerate(pills):
            lt = t - e["t0"]
            if lt < 0: continue
            p = fx.back_out(lt / 0.32); a = fx.clamp01(lt / 0.12) * (0.9 if any(x["t0"] <= t for x in pills[k + 1:]) else 1)
            x, y = e["xy"]; fx.paste(lay, e["im"], x + e["im"].width / 2 - (1 - min(p, 1)) * 60, y + e["im"].height / 2, 0.85 + 0.15 * p, 0, a)
        g = group_at(t)
        if g:
            fc = F("cap", st["caption"]["size"]); keys = keys_of(g); sp = fc.getlength(" ")
            txt = [w["w"].strip(",") for w in g]; x = W / 2 - (sum(fc.getlength(s) for s in txt) + sp * (len(txt) - 1)) / 2
            for s, w in zip(txt, g):
                a = word_a(w, t)
                if a > 0:
                    hot = w in keys; sc = 1 + (0.22 * (1 - fx.back_out((t - w["t0"] + 0.05) / 0.22)) if hot else 0)
                    im = fx.text_img(s, fc, C["yellow"] if hot else C["white"], stroke=4, stroke_fill=(0, 0, 0))
                    fx.paste(lay, im, x + fc.getlength(s) / 2, st["caption"]["y"], sc, 0, a)
                x += fc.getlength(s) + sp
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
