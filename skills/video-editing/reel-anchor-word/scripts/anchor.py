"""Anchor-word reel renderer (9:16): one word stays locked at the same spot for the whole video while the
background cuts on every beat through the user's clips with graphic treatments (duotone orange/green/pink, mono,
echo trail, contact grid, repeated-word wall, rotating text ring, giant cropped word). Ends on a question card
built around the same word.
Usage: python scripts/anchor.py PLAN.json [--preview]   (renders go to out/ beside the plan, or $REEL_OUT)"""
import json, os, sys, math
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
st = json.load(open(os.path.join(HERE, "style.json"), encoding="utf-8"))
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"]); C = {k: tuple(v) for k, v in st["colors"].items()}
root = P(plan.get("footage_dir") or ""); mus = P(plan["music"]["path"]); WORD = plan["word"]
SRC = lambda p: P(p if os.path.isabs(p) or not root else os.path.join(root, p))   # footage_dir + src, or src relative to the plan
if not os.path.exists(mus): raise SystemExit("music not found: " + mus)
AY = int(H * st["word"]["y"])

bt = fx.beats(mus, plan["music"]["start"], plan["max_seconds"] + 4); step = float(np.median(np.diff(bt)))
grid = [bt[0] - step * k for k in range(int(bt[0] / step), 0, -1)] + bt
bt_at = lambda i: grid[i] if i < len(grid) else grid[-1] + (i - len(grid) + 1) * step
segs = plan["segments"] + [{"fx": "end", "beats": plan["end_card"]["beats"]}]
cuts = [0.0]; b = 0
for s in segs: b += s["beats"]; cuts.append(bt_at(b))
cuts[-1] = min(cuts[-1], plan["max_seconds"]); DUR = cuts[-1]; print("cuts", [round(c, 2) for c in cuts])

def duo(img, dark, light):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    g = np.clip((g - 0.12) / 0.76, 0, 1)[..., None]
    return (np.float32(dark[::-1]) * (1 - g) + np.float32(light[::-1]) * g).astype(np.uint8)
def mono(img): g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); return cv2.cvtColor(cv2.equalizeHist(g), cv2.COLOR_GRAY2BGR)
TREAT = {"color": lambda x: x, "mono": mono,
         "orange": lambda x: duo(x, C["ink"], C["orange"]), "green": lambda x: duo(x, C["green_dk"], C["cream"]),
         "pink": lambda x: duo(x, C["orange"], C["pink"]), "redmono": lambda x: duo(x, (40, 10, 6), C["orange"])}

word_img = fx.text_img(WORD, F("word", st["word"]["size"]), C["white"], shadow=(0, 0, 0), glow_px=12)
def anchor(lay, col=None, a=1.0):
    im = word_img if col is None else fx.text_img(WORD, F("word", st["word"]["size"]), col)
    fx.paste(lay, im, W / 2, AY, 1.0, 0, a)

def wall_layer(lt, seg):
    lay = Image.new("RGBA", (W, H), C["ink"] + (255,)); d = ImageDraw.Draw(lay); f = F("word", 64)
    line = ("  ".join([WORD] * 12)); lh = 74; off = (lt * 220) % f.getlength(WORD + "  ")
    for r in range(H // lh + 1):
        col = C["orange"] if r % 3 == 1 else C["cream"]; x = -off * (1 if r % 2 else -1) - 200
        d.text((x, r * lh - 10), line, font=f, fill=col + (255,))
    return lay

def ring_layer(lt, seg):
    lay = Image.new("RGBA", (W, H), C["green_dk"] + (255,)); f = F("word", 46)
    for k, (R, n, sp) in enumerate([(300, 16, 40), (430, 22, -28), (560, 28, 20), (690, 34, -14)]):
        for j in range(n):
            ang = 360 * j / n + lt * sp; a = math.radians(ang)
            im = fx.text_img(WORD, f, C["orange"] if (j + k) % 3 == 0 else C["cream"])
            fx.paste(lay, im, W / 2 + R * math.cos(a), AY + R * math.sin(a), 1, -ang - 90, 1)
    return lay

def scene(seg, n):
    kind = seg.get("fx", "color")
    if kind == "end": return None
    if kind == "grid":
        cw, ch = W // 4, H // 4; tiles = [fx.read_clip(SRC(c["src"]), c.get("ss", 0), n, cw, ch, FPS) for c in seg["clips"]]
        out = []
        for i in range(n):
            img = np.zeros((H, W, 3), np.uint8)
            for k in range(16):
                t = tiles[k % len(tiles)][min(i + k * 2, n - 1)]; tr = ["orange", "green", "pink", "color"][k % 4]
                img[(k // 4) * ch:(k // 4 + 1) * ch, (k % 4) * cw:(k % 4 + 1) * cw] = TREAT[tr](t)
            out.append(img)
        return out
    if kind in ("wall", "ring"): return [kind] * n
    fr = fx.read_clip(SRC(seg["src"]), seg.get("ss", 0), n, W, H, FPS, seg.get("speed", 1.0), seg.get("cx", 0.5))
    tr = TREAT[seg.get("treat", "color")]; out = []
    for i, f in enumerate(fr):
        img = tr(fx.zoom(f, 1.04 + 0.05 * i / n))
        if kind == "echo":   # trailing copies of the frame, offset and tinted (lighten blend)
            base = img.astype(np.float32)
            for k, col in ((3, C["pink"]), (2, C["orange"]), (1, C["cream"])):
                sh = duo(np.roll(f, -k * 90, axis=1), C["ink"], col).astype(np.float32) * (0.9 - 0.2 * k)
                base = np.maximum(base, sh)
            img = base.astype(np.uint8)
        out.append(img)
    return out

def render_seg(k, seg, n, frames):
    res = []
    for i in range(n):
        lt = i / FPS; kind = seg.get("fx", "color")
        if kind == "end":
            ec = plan["end_card"]; lay = Image.new("RGBA", (W, H), C["green_dk"] + (255,)); f = F("word", st["word"]["size"])
            for j, (txt, dy) in enumerate([(t, -(len(ec["above"]) - j) * 150) for j, t in enumerate(ec["above"])] +
                                          [(t, (j + 1) * 150) for j, t in enumerate(ec["below"])]):
                a = fx.ease_out((lt - 0.12 * j) / 0.2)
                if a > 0: fx.paste(lay, fx.text_img(txt, f, C["cream"]), W / 2, AY + dy + (1 - a) * 30, 1, 0, a)
            anchor(lay, C["orange"])
            if ec.get("handle"): fx.paste(lay, fx.text_img(ec["handle"], F("mono", 30), C["cream"]), W / 2, AY + (len(ec["below"]) + 1) * 150 + 40, 1, 0, fx.ease_out((lt - 0.6) / 0.3))
            res.append(np.asarray(lay)[..., :3][..., ::-1].copy()); continue
        fr = frames[i]
        if isinstance(fr, str):
            lay = wall_layer(lt, seg) if fr == "wall" else ring_layer(lt, seg)
            hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            if fr == "wall":
                d = ImageDraw.Draw(hl); bw = word_img.width; d.rectangle([W / 2 - bw / 2 - 10, AY - 90, W / 2 + bw / 2 + 10, AY + 90], fill=C["ink"] + (255,))
            lay.alpha_composite(hl); anchor(lay, C["pink"] if fr == "wall" else None)
            res.append(np.asarray(lay)[..., :3][..., ::-1].copy()); continue
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if kind == "giant":
            g = fx.text_img(WORD.upper(), F("giant", 330), C["orange"]); fx.paste(lay, g, W / 2, 190 + (1 - fx.ease_out(lt / 0.2)) * -120, 1, 0, 1)
        anchor(lay)
        if seg.get("select"):  # design-tool selection box around the word
            d = ImageDraw.Draw(lay); bw = word_img.width / 2 - 20; x0, x1, y0, y1 = W / 2 - bw, W / 2 + bw, AY - 70, AY + 70
            d.rectangle([x0, y0, x1, y1], outline=C["orange"] + (255,), width=4)
            for (x, y) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)): d.rectangle([x - 9, y - 9, x + 9, y + 9], fill=(255, 255, 255, 255), outline=C["orange"] + (255,), width=3)
        res.append(fx.composite(fr, lay))
    return res

idx = [(int(round(cuts[k] * FPS)), int(round(cuts[k + 1] * FPS))) for k in range(len(segs))]
if PREVIEW:
    shots = []
    for k, (s, (a, b_)) in enumerate(zip(segs, idx)):
        n = b_ - a; shots.append(render_seg(k, s, n, scene(s, n))[n // 2])
    fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 5); sys.exit()
tmp = os.path.join(OUTD, "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for k, (s, (a, b_)) in enumerate(zip(segs, idx)):
    n = b_ - a
    for f in render_seg(k, s, n, scene(s, n)): enc.write(f)
enc.close()
mix = fx.Mix(DUR); mix.music(mus, plan["music"]["start"], 0, 0.05, 0.8)
for k, s in enumerate(segs):
    if s.get("sfx"): mix.add(fx.load_audio(P(st["sfx"][s["sfx"]])), cuts[k] - 0.05, st["sfx_db"])
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); mix.mux(tmp, out, st["lufs"]); print("wrote", out)
