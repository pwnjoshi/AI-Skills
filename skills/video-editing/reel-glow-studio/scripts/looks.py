"""Dark glow studio look (9:16) for an already-cut talking-head take + its voice. Every beat is anchored to a spoken word.

  Dark moody grade around the face, orange glow arcs around the head, text curved over the head,
  tilted dark panels with big orange gradient words, glowing key-word captions, circle-mask end card.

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
LOOK = plan.get("look", "glow")
if LOOK != "glow": raise SystemExit('this skill renders the "glow" look only (plan "look": "' + str(LOOK) + '")')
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

# ================================================================ GLOW
if LOOK == "glow":
    GR = st["grade"]; yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    FM = np.clip(1.5 - np.sqrt(((xx - fcx) / (fh * 0.85)) ** 2 + ((yy - fcy - fh * 0.25) / (fh * 1.25)) ** 2), 0, 1)[..., None]
    GM = (GR["outside"] + (1 - GR["outside"]) * FM).astype(np.float32); del yy, xx
    def grade(f):
        x = (f.astype(np.float32) - 128) * GR["contrast"] + 128 + GR["lift"]; x *= GM
        lum = x.mean(2, keepdims=True) / 255
        x[..., 0:1] += GR["teal"] * 60 * (1 - lum) - 8 * lum; x[..., 2:3] += GR["warm"] * 50 * lum - 6 * (1 - lum)
        return np.clip(x, 0, 255).astype(np.uint8)
    AR = st["arcs"]; RX, RY = fh * AR["rx"], fh * AR["ry"]; AS = int(2 * max(RX, RY) + 4 * AR["glow"] + 40)
    flare_times = [e["t0"] for e in events]
    def arcs(img, t):
        fl = max([math.exp(-max(t - x, 0) * 2.2) for x in flare_times if x <= t] + [0]); k = AR["base"] + (1 - AR["base"]) * fl
        m = Image.new("L", (AS, AS), 0); d = ImageDraw.Draw(m); c = AS / 2; box = [c - RX, c - RY, c + RX, c + RY]
        a1 = 200 + t * AR["speed"]; d.arc(box, a1, a1 + AR["sweep"], fill=255, width=AR["width"])
        d.arc(box, a1 + 180, a1 + 180 + AR["sweep"] * 0.6, fill=200, width=max(3, AR["width"] - 4))
        core = np.asarray(m, np.float32) / 255; glow = np.asarray(m.filter(ImageFilter.GaussianBlur(AR["glow"])), np.float32) / 255 * 2.2
        add = (glow[..., None] * np.array(C["orange"][::-1], np.float32) + core[..., None] * np.array(C["amber"][::-1], np.float32)) * k
        x0, y0 = int(fcx - AS / 2), int(fcy - AS / 2); x1, y1 = max(x0, 0), max(y0, 0); x2, y2 = min(x0 + AS, W), min(y0 + AS, H)
        reg = img[y1:y2, x1:x2].astype(np.float32); a = add[y1 - y0:y2 - y0, x1 - x0:x2 - x0]
        img[y1:y2, x1:x2] = np.clip(255 - (255 - reg) * (255 - np.clip(a, 0, 255)) / 255, 0, 255).astype(np.uint8)
    CV = st["curve"]
    for e in of("curve"):
        fc = F("curve", CV["size"]); R = fh * CV["r"]; s = e["text"]; total = fc.getlength(s); span = total / R; acc = -span / 2; chars = []
        for ch in s:
            cw = fc.getlength(ch); phi = acc + cw / 2 / R; acc += cw / R
            if ch.strip():
                im = fx.text_img(ch, fc, C["white"], glow=C["orange"], glow_px=8).rotate(-math.degrees(phi), resample=Image.BICUBIC, expand=True)
                chars.append((im, fcx + R * math.sin(phi), fcy - R * math.cos(phi)))
        e["chars"] = chars
    PN = st["panel"]
    for e in of("panel"):
        fp = F("panel", PN["size"]); s = e["text"].upper()
        while fp.getlength(s) > PN["w"] - 100 and fp.size > 70: fp = F("panel", fp.size - 6)
        im = Image.new("RGBA", (PN["w"] + 60, PN["h"] + 60), (0, 0, 0, 0)); gl = Image.new("L", im.size, 0)
        ImageDraw.Draw(gl).rounded_rectangle([30, 30, 30 + PN["w"], 30 + PN["h"]], 40, outline=255, width=10)
        og = Image.new("RGBA", im.size, C["orange"] + (0,)); og.putalpha(gl.filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.9))); im.alpha_composite(og)
        ImageDraw.Draw(im).rounded_rectangle([30, 30, 30 + PN["w"], 30 + PN["h"]], 40, fill=C["panel"] + (232,), outline=C["orange"] + (170,), width=3)
        wt = grad_text(s, fp, C["amber"], C["orange"], glow=C["orange"], glow_px=12, glow_gain=1.0)
        im.alpha_composite(wt, (int(im.width / 2 - wt.width / 2), int(im.height / 2 - wt.height / 2))); e["rgba"] = np.asarray(im)
    def tilt(rgba, deg, zrot):
        h, w = rgba.shape[:2]; th = math.radians(deg); f = 1400.0; pts = []
        for x, y in [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]:
            z = x * math.sin(th); xx = x * math.cos(th); s = f / (f + z); pts.append((xx * s, y * s))
        c, sn = math.cos(math.radians(zrot)), math.sin(math.radians(zrot)); pts = [(x * c - y * sn, x * sn + y * c) for x, y in pts]
        ox = w * 0.6; oy = h * 0.6; dst = np.float32([(x + w / 2 + ox, y + h / 2 + oy) for x, y in pts])
        M = cv2.getPerspectiveTransform(np.float32([(0, 0), (w, 0), (w, h), (0, h)]), dst)
        return cv2.warpPerspective(rgba, M, (int(w * 2.2), int(h * 2.2)), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    END = plan.get("end_word"); ES = st["end"]; T_END = DUR - ES["secs"] if END else DUR + 1; EMASK = circle_mask(ES["d"])
    if END:
        END_IM = grad_text(END.upper(), F("end", ES["size"]), C["gold_top"], C["gold_bot"], glow=C["orange"], glow_px=16, glow_gain=0.9)
        END_LINE = fx.text_img(plan["end_line"], F("cap", 46), C["white"]) if plan.get("end_line") else None
    def end_card(f, t):
        bg = cv2.resize(cv2.resize(grade(f), (W // 16, H // 16), interpolation=cv2.INTER_AREA), (W, H), interpolation=cv2.INTER_LINEAR)
        bg = (bg * 0.35).astype(np.uint8); d = ES["d"]; cx, cy = W // 2, int(H * ES["y"])
        sq = cv2.resize(face_square(f, fh * 1.6, 0.08), (d, d), interpolation=cv2.INTER_AREA); put(bg, sq, cx - d // 2, cy - d // 2, EMASK)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ring = Image.new("L", (W, H), 0)
        ImageDraw.Draw(ring).ellipse([cx - d / 2 - 6, cy - d / 2 - 6, cx + d / 2 + 6, cy + d / 2 + 6], outline=255, width=8)
        og = Image.new("RGBA", (W, H), C["orange"] + (0,)); og.putalpha(ring.filter(ImageFilter.GaussianBlur(12)).point(lambda v: min(255, v * 2))); lay.alpha_composite(og)
        ImageDraw.Draw(lay).ellipse([cx - d / 2 - 4, cy - d / 2 - 4, cx + d / 2 + 4, cy + d / 2 + 4], outline=C["amber"] + (255,), width=4)
        lt = t - T_END; p = fx.back_out((lt - 0.15) / 0.4)
        fx.paste(lay, END_IM, W / 2, cy + d / 2 + 170, 0.8 + 0.2 * min(p, 1), 0, fx.clamp01((lt - 0.15) / 0.15))
        if END_LINE: fx.paste(lay, END_LINE, W / 2, cy + d / 2 + 290, 1, 0, fx.clamp01((lt - 0.45) / 0.25))
        return fx.composite(bg, lay)

    def skip(i): SRC.next()

    def frame(i):
        t = i / FPS; f = SRC.next(); img = grade(f); arcs(img, t); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for e in active("curve", t):
            lt = t - e["t0"]; out = fx.clamp01((e["t1"] - t) / 0.25); n = len(e["chars"])
            for k, (im, x, y) in enumerate(e["chars"]):
                a = fx.clamp01((lt - 0.4 * k / max(n, 1)) / 0.12) * out
                if a > 0: fx.paste(lay, im, x, y, 1, 0, a)
        for e in active("panel", t):
            lt = t - e["t0"]; p = fx.ease_out(lt / 0.45); a = min(fx.clamp01(lt / 0.12), fx.clamp01((e["t1"] - t) / 0.2))
            r = tilt(e["rgba"], PN["tilt"] + (1 - p) * 32, PN["zrot"]); im = Image.fromarray(r, "RGBA")
            fx.paste(lay, im, W / 2, H * PN["y"] + (1 - p) * 60, 0.75 + 0.25 * fx.back_out(lt / 0.4), 0, a)
        g = group_at(t)
        if g:
            keys = keys_of(g); fc, fk = F("cap", st["caption"]["size"]), F("key", st["caption"]["size"] + 8)
            fonts = [fk if w in keys else fc for w in g]; sp = fc.getlength(" "); txt = [w["w"].strip(",") for w in g]
            x = W / 2 - (sum(fo.getlength(s) for fo, s in zip(fonts, txt)) + sp * (len(txt) - 1)) / 2
            for s, w, fo in zip(txt, g, fonts):
                a = word_a(w, t)
                if a > 0:
                    im = fx.text_img(s.upper() if w in keys else s, fo, C["amber"] if w in keys else C["white"],
                                     glow=C["orange"] if w in keys else None, glow_px=10, shadow=None if w in keys else (0, 0, 0))
                    fx.paste(lay, im, x + fo.getlength(s.upper() if w in keys else s) / 2, st["caption"]["y"], 1, 0, a)
                x += fo.getlength(s.upper() if w in keys else s) + sp
        out = fx.composite(img, lay)
        if END and t >= T_END:
            k = fx.ease_io((t - T_END) / 0.35); ec = end_card(f, t); out = (out * (1 - k) + ec * k).astype(np.uint8)
        return out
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
