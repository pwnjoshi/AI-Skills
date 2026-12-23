"""UI-explainer renderer (9:16) for an already-cut talking-head video + voice:
two-tier captions (small grey context line + big bold yellow key words), yellow icon chips that pop beside the
speaker while the background blurs around the face, and white "paper" cut-aways with a phone wireframe whose
UI blocks build in. Beats anchor to spoken words.
Usage: python scripts/explainer.py PLAN.json [--preview]   (renders go to out/ beside the plan, or $REEL_OUT)"""
import json, os, sys
import numpy as np, cv2
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
plan = json.load(open(sys.argv[1], encoding="utf-8")); PREVIEW = "--preview" in sys.argv
OUTD = os.path.dirname(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); os.makedirs(OUTD, exist_ok=True)
st = json.load(open(os.path.join(HERE, "style.json"), encoding="utf-8"))
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"]); C = {k: tuple(v) for k, v in st["colors"].items()}
P = fx.resolver(sys.argv[1])
voice = P(plan["voice"]); DUR = plan.get("seconds") or fx.duration(voice); N = int(DUR * FPS)
words = fx.transcribe(voice, os.path.join(OUTD, "words.json"))
accent = {fx.norm(w) for w in plan.get("accent", [])}

# anchor beats to words, in order
wi = 0
for b in plan["beats"]:
    if b.get("nth"):   # absolute n-th occurrence of the word (1-based) instead of "next after the previous beat"
        hits = [k for k, w in enumerate(words) if fx.norm(w["w"]) == fx.norm(b["at"])]
        if len(hits) < b["nth"]: raise SystemExit(f'anchor word "{b["at"]}" occurs {len(hits)} times, not {b["nth"]}')
        wi = hits[b["nth"] - 1]
    while wi < len(words) and fx.norm(words[wi]["w"]) != fx.norm(b["at"]): wi += 1
    if wi >= len(words): raise SystemExit("anchor word not found: " + b["at"])
    b["t0"] = words[wi]["t0"] + b.get("offset", 0); b["t1"] = b["t0"] + b["dur"]; wi += 1
print([(b["type"], round(b["t0"], 2)) for b in plan["beats"]])

face = plan.get("face", st["face"]); fcx, fcy, fh = face["cx"] * W, face["cy"] * H, face["h"] * H
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
FACE_M = np.clip(1.6 - np.sqrt(((xx - fcx) / (fh * 0.75)) ** 2 + ((yy - fcy) / (fh * 0.95)) ** 2), 0, 1)[..., None]

groups, cur = [], []
for w in words:
    cur.append(w)
    if len(cur) >= st["captions"]["max_words"] or w["w"].endswith((".", ",", "?", "!")): groups.append(cur); cur = []
if cur: groups.append(cur)

STOP = set("a an the and or but so to of in on at for with as is are was were be been am i you he she it we they me my your our "
           "his her its their this that these those here there do did does have has had not no just than then from by up out over "
           "into about if when what who how all very really also".split())
def key_word(g):
    """No accent word in this phrase: pick a number first, else the longest non-filler word (never 'on', 'the', ...)."""
    cand = [w for w in g if fx.norm(w["w"]) and fx.norm(w["w"]) not in STOP]
    if not cand: return g[-1]
    num = [w for w in cand if any(ch.isdigit() for ch in w["w"])]
    return num[0] if num else max(cand, key=lambda w: len(fx.norm(w["w"])))

# soft dark band behind the captions so the small line stays readable over busy clothes/backgrounds
_by = np.exp(-((np.arange(360) - 180) / 95.0) ** 2); _bx = np.clip(np.minimum(np.arange(W), W - 1 - np.arange(W)) / 220.0, 0, 1)
BAND = np.zeros((360, W, 4), np.uint8); BAND[..., 3] = (st["captions"].get("band", 120) * _by[:, None] * _bx[None, :]).astype(np.uint8)
BAND = Image.fromarray(BAND, "RGBA")

def captions(lay, t, y_override=None):
    g = next((g for g in groups if g[0]["t0"] - 0.05 <= t <= g[-1]["t1"] + 0.2), None)
    if not g: return
    cs = dict(st["captions"]); on_paper = bool(y_override)
    if y_override: cs["y"] = y_override
    small = [w for w in g if fx.norm(w["w"]) not in accent]; big = [w for w in g if fx.norm(w["w"]) in accent]
    if not big:
        kw = key_word(g); big = [kw]; small = [w for w in g if w is not kw]
    fs, fb = F("small", cs["small_size"]), F("big", cs["big_size"])
    if not on_paper:
        ba = fx.ease_out((t - g[0]["t0"] + 0.06) / 0.2)
        if ba > 0:
            band = BAND if ba >= 1 else Image.fromarray((np.asarray(BAND) * np.array([1, 1, 1, ba])).astype(np.uint8), "RGBA")
            lay.alpha_composite(band, (0, int(cs["y"] - cs["big_size"] * 0.45 - 180)))
    def line(ws, f, y, col, up):
        txt = [(w["w"].upper() if up else w["w"]).strip(",") for w in ws]; sp = f.getlength(" ")
        x = W / 2 - (sum(f.getlength(s) for s in txt) + sp * (len(txt) - 1)) / 2
        for s, w in zip(txt, ws):
            a = fx.ease_out((t - w["t0"] + 0.06) / 0.14)
            if a > 0:
                sc = 1 + 0.25 * (1 - fx.back_out((t - w["t0"] + 0.06) / 0.2)) if up else 1
                if up or not on_paper: im = fx.text_img(s, f, col, stroke=cs["stroke"] if up else 4, stroke_fill=(0, 0, 0))
                else: im = fx.text_img(s, f, C["ink"])            # small line on white paper: plain ink, no grey smudge
                fx.paste(lay, im, x + f.getlength(s) / 2, y, sc, 0, a)
            x += f.getlength(s) + sp
    if small: line(small, fs, cs["y"] - cs["big_size"] * 0.85, C["grey"], False)
    line(big, fb, cs["y"], C["yellow"], True)

def chip(lay, b, lt):
    p = fx.back_out(lt / 0.3); out = fx.clamp01((b["dur"] - lt) / 0.2); a = min(fx.clamp01(lt / 0.12), out)
    f = F("chip", 46); fi = F("big", 44); lw = f.getlength(b["label"]); h = 104; w = int(lw + h + 64)
    im = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([24, 28, 20 + w, 24 + h], h // 2, fill=(0, 0, 0, 90))                      # shadow
    d.rounded_rectangle([20, 20, 20 + w, 20 + h], h // 2, fill=C["yellow"] + (255,))
    d.ellipse([30, 30, 30 + h - 20, 30 + h - 20], fill=C["ink"] + (255,))
    ic = b.get("icon", "•"); d.text((30 + (h - 20) / 2 - fi.getlength(ic) / 2, 30 + (h - 20) / 2 - 30), ic, font=fi, fill=C["yellow"] + (255,))
    d.text((30 + h, 20 + h / 2 - 32), b["label"], font=f, fill=C["ink"] + (255,))
    x = W * b.get("x", 0.5); y = H * b.get("y", 0.3)
    fx.paste(lay, im, x, y + (1 - min(p, 1)) * 30, 0.6 + 0.4 * p, b.get("rot", -3), a)

def paper(b, lt, src):
    img = np.empty((H, W, 3), np.uint8); img[:] = C["paper"][::-1]
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    ft = F("big", 84); tt = b["title"].upper(); ti = fx.text_img(tt, ft, C["ink"])
    fx.paste(lay, ti, W / 2, 300, 1, 0, fx.ease_out(lt / 0.25))
    pw, ph = 560, 1100; px, py = W / 2 - pw / 2, 460 + (1 - fx.ease_out(lt / 0.35)) * 200
    d.rounded_rectangle([px, py, px + pw, py + ph], 70, fill=(255, 255, 255, 255), outline=C["ink"] + (255,), width=8)
    d.rounded_rectangle([W / 2 - 80, py + 26, W / 2 + 80, py + 60], 17, fill=C["ink"] + (255,))
    blocks = b.get("blocks", ["bar", "card", "card", "row", "row"]); y = py + 110
    for k, kind in enumerate(blocks):
        a = fx.ease_out((lt - 0.25 - k * 0.12) / 0.2)
        if a <= 0: break
        dx = (1 - a) * 60; col = C["yellow"] if kind == "card" and k == 1 else (230, 230, 226)
        hh = {"bar": 70, "card": 260, "row": 60}[kind]
        d.rounded_rectangle([px + 40 + dx, y, px + pw - 40 + dx, y + hh], 22, fill=col + (int(255 * a),)); y += hh + 28
    if b.get("cursor", True):
        cx, cy = px + pw * 0.7, py + 520 - 120 * fx.ease_io((lt - 0.6) / 0.5)
        d.polygon([(cx, cy), (cx, cy + 60), (cx + 16, cy + 46), (cx + 30, cy + 74), (cx + 40, cy + 68), (cx + 26, cy + 42), (cx + 46, cy + 40)], fill=C["ink"] + (255,), outline=(255, 255, 255, 255))
    # small presenter bubble bottom-left keeps the speaker present
    s = cv2.resize(src[int(fcy - fh * 0.7):int(fcy + fh * 0.7), int(fcx - fh * 0.7):int(fcx + fh * 0.7)], (240, 240))
    m = np.zeros((240, 240), np.uint8); cv2.circle(m, (120, 120), 118, 255, -1)
    reg = img[H - 380:H - 140, 60:300]; reg[m > 0] = s[m > 0]
    cv2.circle(img, (180, H - 260), 120, C["yellow"][::-1], 8, cv2.LINE_AA)
    return fx.composite(img, lay)

src = fx.Stream(P(plan["video"]), W, H, FPS)
def frame(i):
    t = i / FPS; f = src.next(); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    act = [b for b in plan["beats"] if b["t0"] <= t < b["t1"]]
    pb = next((b for b in act if b["type"] == "paper"), None)
    if pb: img = paper(pb, t - pb["t0"], f)
    else:
        img = f; cb = [b for b in act if b["type"] == "chip"]
        if cb:
            lt = t - cb[0]["t0"]; k = min(fx.ease_out(lt / 0.25), fx.clamp01((cb[0]["dur"] - lt) / 0.25))
            blur = cv2.GaussianBlur(f, (0, 0), st["blur_sigma"]); dim = blur.astype(np.float32) * (1 - 0.25 * k)
            m = FACE_M * 1.0; mix = m + (1 - m) * (1 - k)
            img = (f * mix + dim * (1 - mix)).astype(np.uint8)
            img = fx.zoom(img, 1 + 0.05 * k, fcx, fcy)
            for b in cb: chip(lay, b, t - b["t0"])
    captions(lay, t, st["captions"]["paper_y"] if pb else None)
    return fx.composite(img, lay)

if PREVIEW:
    want = sorted({round(b["t0"] + 0.6, 2) for b in plan["beats"]} | {0.8, DUR * 0.95}); shots = []
    for i in range(N):
        f = frame(i)
        if any(abs(i / FPS - t) < 0.5 / FPS for t in want): shots.append(f)
    fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 4); sys.exit()
tmp = os.path.join(OUTD, "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for i in range(N): enc.write(frame(i))
enc.close()
mix = fx.Mix(DUR); mix.add(fx.load_audio(voice), 0, -1)
if plan.get("music"): mix.music(P(plan["music"]["path"]), plan["music"]["start"], plan["music"]["db"])
for b in plan["beats"]: mix.add(fx.load_audio(P(st["sfx"]["pop" if b["type"] == "chip" else "whoosh"])), b["t0"] - 0.03, st["sfx_db"])
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); mix.mux(tmp, out, st["lufs"]); print("wrote", out)
