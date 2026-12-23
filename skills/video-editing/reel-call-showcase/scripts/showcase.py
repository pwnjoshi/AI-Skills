"""Call / screen showcase renderer (9:16): two rounded webcam panels with name tags on top, a browser-framed
screen panel below that scrolls a tall page image (or plays a screen recording), word-timed captions at the top
(white sans + accent words in green serif italic), active-speaker ring from voice loudness, click SFX on scroll moves.
Usage: python scripts/showcase.py PLAN.json [--preview]   (renders go to out/ beside the plan, or $REEL_OUT)"""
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
L = st["layout"]; m = L["margin"]; gap = L["gap"]
cam_w = (W - 2 * m - gap) // 2; cam_h = int(cam_w * L["cam_aspect"]); cam_y = L["cam_y"]
scr_y = cam_y + cam_h + gap; scr_h = H - scr_y - L["bottom"]; scr_w = W - 2 * m; bar = L["browser_bar"]

def rounded_mask(w, h, r):
    mk = Image.new("L", (w, h), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, w - 1, h - 1], r, fill=255)
    return np.asarray(mk).astype(np.float32)[..., None] / 255
CAM_M = rounded_mask(cam_w, cam_h, L["radius"]); SCR_M = rounded_mask(scr_w, scr_h, L["radius"])

for _p in [voice] + [P(c["src"]) for c in plan["cams"]] + [P(plan["screen"]["src"])]:
    if not os.path.exists(_p): raise SystemExit(f"input not found: {_p} (relative paths start from the plan's folder)")
cams = [fx.Stream(P(c["src"]), cam_w, cam_h, FPS) for c in plan["cams"]]
scr = plan["screen"]
if scr["src"].lower().endswith((".png", ".jpg", ".jpeg")):
    page = cv2.imread(P(scr["src"]))
    if page is None: raise SystemExit(f"screen image not found or unreadable: {P(scr['src'])}")
    page = cv2.resize(page, (scr_w, int(page.shape[0] * scr_w / page.shape[1])), interpolation=cv2.INTER_AREA)
    if page.shape[0] < scr_h - bar:   # short (e.g. 16:9) screenshot: pad the bottom with its own edge colour instead of crashing
        page = cv2.copyMakeBorder(page, 0, scr_h - bar - page.shape[0], 0, 0, cv2.BORDER_REPLICATE)
    vid = None
else: page = None; vid = fx.Stream(P(scr["src"]), scr_w, scr_h - bar, FPS)
keys = scr.get("scroll", [[0, 0]])  # [[t, fraction 0..1], ...]
def scroll_at(t):
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t0 <= t <= t1: return a + (b - a) * fx.ease_io((t - t0) / max(t1 - t0, 1e-3))
    return keys[-1][1] if t > keys[-1][0] else keys[0][1]

y_, sr = None, 48000
aud = fx.load_audio(voice).mean(1); hop = fx.SR // FPS; aud = np.pad(aud, (0, max(0, (N + 2) * hop - len(aud))))
env = np.array([np.sqrt(np.mean(aud[i * hop:(i + 1) * hop] ** 2)) for i in range(N + 1)]); env /= env.max() + 1e-9
env = np.convolve(env, np.ones(6) / 6, "same")

def place(img, tile, mask, x, y):
    h, w = tile.shape[:2]; reg = img[y:y + h, x:x + w].astype(np.float32)
    img[y:y + h, x:x + w] = (tile * mask + reg * (1 - mask)).astype(np.uint8)

groups = []; cur = []
for w in words:
    cur.append(w)
    if len(cur) >= st["captions"]["max_words"] or w["w"].endswith((".", ",", "?", "!")): groups.append(cur); cur = []
if cur: groups.append(cur)

def captions(lay, t):
    g = next((g for g in groups if g[0]["t0"] - 0.05 <= t <= g[-1]["t1"] + 0.25), None)
    if not g: return
    cs = st["captions"]; fs, fa = F("sans", cs["size"]), F("accent", int(cs["size"] * 1.12)); sp = fs.getlength(" ")
    parts = [(w["w"], fa if fx.norm(w["w"]) in accent else fs, fx.norm(w["w"]) in accent, w["t0"]) for w in g]
    tw = sum(f.getlength(s) for s, f, _, _ in parts) + sp * (len(parts) - 1); x = W / 2 - tw / 2; d = ImageDraw.Draw(lay)
    for s, f, acc, t0 in parts:
        a = fx.ease_out((t - t0 + 0.08) / 0.15)
        if a > 0:
            col = C["accent"] if acc else C["text"]
            d.text((x, cs["y"] + (1 - a) * 14 - (8 if acc else 0)), s, font=f, fill=col + (int(255 * a),))
        x += f.getlength(s) + sp

def frame(i):
    t = i / FPS; img = np.empty((H, W, 3), np.uint8); img[:] = C["bg"][::-1]
    pin = fx.ease_out(t / 0.45)
    for k, (cs, c) in enumerate(zip(cams, plan["cams"])):
        f = cs.next()
        if c.get("mirror"): f = f[:, ::-1]
        if c.get("tint"): f = np.clip(f.astype(np.float32) * np.float32(c["tint"][::-1]) / 255, 0, 255).astype(np.uint8)
        place(img, f, CAM_M, m + k * (cam_w + gap), cam_y + int((1 - pin) * 60))
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for k, c in enumerate(plan["cams"]):
        x = m + k * (cam_w + gap); y = cam_y + int((1 - pin) * 60)
        lvl = env[min(i, len(env) - 1)] if c.get("speaker") else 0
        if lvl > st["layout"].get("speaker_threshold", 0.08): d.rounded_rectangle([x - 4, y - 4, x + cam_w + 3, y + cam_h + 3], L["radius"] + 4, outline=C["accent"] + (230,), width=6)
        tag = c["name"]; ft = F("ui", 28); tw = ft.getlength(tag)
        d.rounded_rectangle([x + 16, y + cam_h - 60, x + 40 + tw, y + cam_h - 16], 12, fill=(0, 0, 0, 150))
        d.text((x + 28, y + cam_h - 56), tag, font=ft, fill=(255, 255, 255, 235))
    # screen panel
    tile = np.empty((scr_h, scr_w, 3), np.uint8); tile[:bar] = C["chrome"][::-1]
    if page is not None:
        off = int(scroll_at(t) * max(page.shape[0] - (scr_h - bar), 0)); tile[bar:] = page[off:off + scr_h - bar]
    else: tile[bar:] = vid.next()
    sy = scr_y + int((1 - fx.ease_out((t - 0.15) / 0.5)) * 400)
    if sy < H: place(img, tile[:H - sy], SCR_M[:H - sy], m, sy)
    for k, col in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([m + 24 + k * 34, sy + bar / 2 - 10, m + 44 + k * 34, sy + bar / 2 + 10], fill=col + (255,))
    d.rounded_rectangle([m + 140, sy + 14, m + scr_w - 30, sy + bar - 14], 12, fill=(255, 255, 255, 40))
    d.text((m + 160, sy + bar / 2 - 15), scr.get("url", "localhost"), font=F("ui", 26), fill=(230, 235, 230, 220))
    captions(lay, t)
    return fx.composite(img, lay)

if PREVIEW:
    ts = [0.3, 1.2, DUR * 0.3, DUR * 0.5, DUR * 0.7, DUR * 0.9]; shots = []; i = 0
    for k in range(N):
        f = frame(k)
        if any(abs(k / FPS - t) < 0.5 / FPS for t in ts): shots.append(f)
        if len(shots) == len(ts): break
    fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 4); sys.exit()
tmp = os.path.join(OUTD, "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for i in range(N): enc.write(frame(i))
enc.close()
mix = fx.Mix(DUR); mix.add(fx.load_audio(voice), 0, -1)
if plan.get("music"): mix.music(P(plan["music"]["path"]), plan["music"]["start"], plan["music"]["db"])
for (t0, _), _k in zip(keys[1::2], range(99)): mix.add(fx.load_audio(P(st["sfx"]["click"])), t0, st["sfx_db"])
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); mix.mux(tmp, out, st["lufs"]); print("wrote", out)
