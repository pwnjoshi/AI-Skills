"""Cinematic manifesto renderer (9:16): quiet text cards (small centred white words fading in one by one) alternating
with graded footage framed by HUD corner brackets, a mono label and a slow push; dips to black between items,
letterbox bars, film grain, music bed. Lyric mode (shot "words" / "title") shows the user's OWN words one at a time:
never song lyrics. Usage: python scripts/manifesto.py plan.json [--preview]"""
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
root = P(plan.get("footage_dir") or ""); items = plan["items"]
SRC = lambda p: p if os.path.isabs(p) else (os.path.join(root, p) if root else P(p))
if any(it.get("words") or it.get("title") for it in items):
    print("lyric mode: on-screen words must be the user's own writing, never lyrics from a song")
starts = np.cumsum([0] + [it["s"] for it in items]); DUR = float(starts[-1]); N = int(round(DUR * FPS))
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (1 - st["grade"]["vignette"] * (((_xx - W / 2) / W) ** 2 + ((_yy - H / 2) / H) ** 2) * 2.4)[..., None]
rng = np.random.default_rng(5)

def grade(img):
    g = st["grade"]; x = img.astype(np.float32)
    lum = x.mean(2, keepdims=True); x = lum + (x - lum) * g["sat"]          # desaturate
    x = (x - 128) * g["contrast"] + 128 + g["lift"]
    x = x * np.float32(g["tint"])[::-1] / 255 * 1.0                          # cool/teal tint (RGB in json)
    return np.clip(x * VIG, 0, 255).astype(np.uint8)

def wrap_words(text, f, maxw):
    lines, cur = [], []
    for w in text.split():
        if cur and f.getlength(" ".join(cur + [w])) > maxw: lines.append(cur); cur = []
        cur.append(w)
    return lines + [cur]

def text_layer(text, lt, dur, size, y=0.5, emph=()):
    f = F("text", size); fe = F("text_em", size); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    lines = wrap_words(text, f, W * 0.8); lh = int(size * 1.45); y0 = H * y - lh * len(lines) / 2; k = 0
    out_a = 1 - fx.clamp01((lt - (dur - 0.35)) / 0.35)
    for li, ws in enumerate(lines):
        fonts = [fe if w.strip(".,").lower() in emph else f for w in ws]
        widths = [ff.getlength(w) for ff, w in zip(fonts, ws)]; sp = f.getlength(" ")
        x = W / 2 - (sum(widths) + sp * (len(ws) - 1)) / 2
        for ff, w, wd in zip(fonts, ws, widths):
            a = fx.ease_out((lt - st["text"]["lead"] - k * st["text"]["word_s"]) / 0.35) * out_a
            if a > 0: d.text((x, y0 + li * lh + (1 - a) * 8), w, font=ff, fill=C["text"] + (int(255 * a),))
            x += wd + sp; k += 1
    return lay

def hud(lay, lt, label, idx):
    d = ImageDraw.Draw(lay); m, L, t = st["hud"]["margin"], st["hud"]["len"], st["hud"]["width"]
    p = fx.ease_out(lt / 0.5); a = int(200 * p); col = C["hud"] + (a,)
    bar = st["letterbox"]; top, bot = bar + m, H - bar - m; l, r = m, W - m; Lp = L * p
    for (x, y, sx, sy) in ((l, top, 1, 1), (r, top, -1, 1), (l, bot, 1, -1), (r, bot, -1, -1)):
        d.line([(x, y), (x + sx * Lp, y)], fill=col, width=t); d.line([(x, y), (x, y + sy * Lp)], fill=col, width=t)
    f = F("mono", 26)
    d.text((l + 24, top + 22), f"{idx:02d} / {label.upper()}", font=f, fill=C["hud"] + (int(a * 0.9),))
    tc = f"{int(lt // 60):02d}:{int(lt % 60):02d}:{int((lt * FPS) % FPS):02d}"
    d.text((r - 24 - f.getlength(tc), bot - 48), tc, font=f, fill=C["hud"] + (int(a * 0.7),))
    if int(lt * 2) % 2 == 0: d.ellipse([r - 44, top + 26, r - 28, top + 42], fill=C["rec"] + (a,))
    # thin centre crosshair
    cx, cy = W / 2, H / 2; c = 18 * p; d.line([(cx - c, cy), (cx + c, cy)], fill=C["hud"] + (a // 3,), width=2); d.line([(cx, cy - c), (cx, cy + c)], fill=C["hud"] + (a // 3,), width=2)

def frame_for(i, clips):
    t = i / FPS; k = int(np.searchsorted(starts, t, side="right") - 1); k = min(k, len(items) - 1)
    it = items[k]; lt = t - starts[k]; dur = it["s"]
    if it["type"] == "text":
        img = np.full((H, W, 3), C["bg"][::-1], np.uint8)
        img = fx.composite(img, text_layer(it["text"], lt, dur, it.get("size", st["text"]["size"]), it.get("y", 0.5), {e.strip(".,").lower() for e in it.get("emph", [])}))
    else:
        fr = clips[k][min(int(lt * FPS), len(clips[k]) - 1)]
        img = grade(fx.zoom(fr, 1 + it.get("push", 0.05) * lt / dur))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if it.get("hud", True): hud(lay, lt, it.get("label", ""), k + 1)
        if it.get("words"):   # lyric mode: one small word at a time, centred (equal slices of the shot unless [word, t] pairs)
            ws = [w if isinstance(w, list) else [w, j * dur / len(it["words"])] for j, w in enumerate(it["words"])]
            cur = [w for w, t0 in ws if t0 <= lt][-1:] 
            if cur:
                fw = F("lyric", it.get("size", st["lyric"]["size"])); im = fx.text_img(cur[0], fw, C["text"], shadow=(0, 0, 0), glow_px=8)
                fx.paste(lay, im, W / 2, H * it.get("y", 0.5), 1, 0, 1)
        if it.get("title"):   # big italic-serif title word with soft fade
            ft = F("title", it.get("title_size", st["lyric"]["title_size"])); a = min(fx.ease_out(lt / 0.4), fx.clamp01((dur - lt) / 0.3))
            fx.paste(lay, fx.text_img(it["title"], ft, C["text"], shadow=(0, 0, 0), glow_px=14), W / 2, H * it.get("title_y", 0.5), 1 + 0.03 * lt, 0, a)
        if it.get("text"): lay.alpha_composite(text_layer(it["text"], lt, dur, it.get("size", st["text"]["size"]), it.get("y", 0.78), {e.strip(".,").lower() for e in it.get("emph", [])}))
        img = fx.composite(img, lay)
    fade = st["dip_s"]; a = min(fx.clamp01(lt / fade), fx.clamp01((dur - lt) / fade)) if it["type"] != "text" else 1.0
    img = (img.astype(np.float32) * a)
    bar = st["letterbox"]; img[:bar] = 0; img[H - bar:] = 0
    n = cv2.resize(rng.normal(0, st["grade"]["grain"], (H // 3, W // 3)).astype(np.float32), (W, H))[..., None]
    return np.clip(img + n, 0, 255).astype(np.uint8)

clips = {k: fx.read_clip(SRC(it["src"]), it.get("ss", 0), int(it["s"] * FPS) + 2, W, H, FPS, it.get("speed", 1.0), it.get("cx", 0.5))
         for k, it in enumerate(items) if it["type"] == "shot"}
if PREVIEW:
    ts = [s + it["s"] * 0.7 for s, it in zip(starts, items)]
    fx.sheet([frame_for(int(t * FPS), clips) for t in ts], os.path.join(OUTD, "preview_sheet.jpg"), 4); sys.exit()
tmp = os.path.join(OUTD, "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for i in range(N): enc.write(frame_for(i, clips))
enc.close()
mix = fx.Mix(DUR)
if plan.get("music"): mix.music(P(plan["music"]["path"]), plan["music"].get("start", 0), 0, 1.0, 1.5)
else: print("warning: no music in the plan - the render will be silent apart from any sfx")
for s, it in zip(starts, items):
    if it.get("sfx"): mix.add(fx.load_audio(P(st["sfx"][it["sfx"]])), s, st["sfx_db"])
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); mix.mux(tmp, out, st["lufs"]); print("wrote", out)
