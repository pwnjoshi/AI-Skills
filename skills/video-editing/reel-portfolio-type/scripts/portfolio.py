"""Portfolio typography renderer (9:16). Scene-based, no footage needed:
  count     - big number counts up with a green fill rising inside it + small label
  hello     - short lines typed in, green accent dot after the last letter
  swap      - small kicker ("I build") + big word that swaps (slide/blur) through a list; optional image cards fanning in
  toggle    - dark-mode switch flips the background from light to dark
  tech      - big words replaced by letter-scramble, one after another
  dots      - dot grid gets denser while a number counts up in a box + label
  halftone  - an image (portrait) turned into a dot halftone, with title/subtitle
Usage: python scripts/portfolio.py PLAN.json [--preview]   (renders go to out/ beside the plan, or $REEL_OUT)"""
import json, os, sys, math, random
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

plan = json.load(open(sys.argv[1], encoding="utf-8")); PREVIEW = "--preview" in sys.argv
OUTD = os.path.dirname(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); os.makedirs(OUTD, exist_ok=True)
P = fx.resolver(sys.argv[1])   # plan paths: plan folder first, then the skill folder
st = json.load(open(os.path.join(HERE, "style.json"), encoding="utf-8"))
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"]); C = {k: tuple(v) for k, v in st["colors"].items()}
scenes = plan["scenes"]; t = 0
for s in scenes: s["t0"] = t; t += s["dur"]
DUR = t; N = int(round(DUR * FPS)); dark_from = None
for s in scenes:
    if s["type"] == "toggle": dark_from = s["t0"] + s["dur"] * 0.55
bg_at = lambda tt: C["dark"] if dark_from is not None and tt >= dark_from else C["light"]
fg_at = lambda tt: C["light_text"] if dark_from is not None and tt >= dark_from else C["ink"]

def dot(d, x, y, r, col=None): d.ellipse([x - r, y - r, x + r, y + r], fill=(col or C["green"]) + (255,))

def fmt(v, comma=True): return f"{int(round(v)):,}" if comma else str(int(round(v)))

def s_count(lay, s, lt, tt):
    d = ImageDraw.Draw(lay); p = fx.ease_io(lt / (s["dur"] * 0.7)); v = s.get("from", 0) + (s["to"] - s.get("from", 0)) * p
    txt = fmt(v, s.get("comma", True)) + s.get("suffix", ""); f = F("num", s.get("size", 460))
    im = fx.text_img(txt, f, fg_at(tt)); x0, y0 = W / 2, H * 0.44
    # green fill rising inside the glyphs
    m = np.asarray(im)[..., 3]; fill = np.zeros_like(m); h = m.shape[0]; lvl = int(h * (1 - 0.15 - 0.55 * p))
    fill[lvl:] = m[lvl:]; g = Image.new("RGBA", im.size, C["green"] + (0,)); g.putalpha(Image.fromarray((fill * 0.95).astype(np.uint8)))
    im.alpha_composite(g); fx.paste(lay, im, x0, y0, 1, 0, fx.ease_out(lt / 0.25))
    lab = fx.text_img(s.get("label", ""), F("ui", 54), fg_at(tt)); fx.paste(lay, lab, x0, y0 + im.height / 2 + 10, 1, 0, fx.ease_out((lt - 0.3) / 0.3))

def s_hello(lay, s, lt, tt):
    d = ImageDraw.Draw(lay); f = F("title", s.get("size", 120)); lines = s["lines"]; total = sum(len(l) for l in lines)
    n = int(fx.clamp01(lt / (s["dur"] * 0.6)) * total); y = H * 0.42 - len(lines) * f.size * 0.6; x = 130
    for ln in lines:
        part = ln[:max(0, n)]; n -= len(ln); d.text((x, y), part, font=f, fill=fg_at(tt) + (255,))
        if 0 < len(part) <= len(ln) and n <= 0 and int(lt * 3) % 2 == 0: cx = x + f.getlength(part) + 6; d.rectangle([cx, y + 18, cx + 8, y + f.size * 1.05], fill=C["green"] + (255,))
        y += f.size * 1.2
    if n > 0 or lt > s["dur"] * 0.6: dot(d, x + f.getlength(lines[-1]) + 26, y - f.size * 0.42, 13)

def card(img_path, w, h, tt, k):
    if img_path:
        im = Image.open(P(img_path)).convert("RGB"); im = im.resize((w, int(im.height * w / im.width))).crop((0, 0, w, h))
    else:   # drawn placeholder dashboard card
        im = Image.new("RGB", (w, h), (24, 26, 28)); d = ImageDraw.Draw(im)
        for j in range(7): bh = 40 + (j * 37 + k * 23) % 120; d.rectangle([30 + j * 52, h - 40 - bh, 60 + j * 52, h - 40], fill=C["green"] if j == 4 else (90, 96, 100))
        d.rectangle([30, 30, w * 0.6, 50], fill=(70, 74, 78)); d.rectangle([30, 70, w * 0.4, 84], fill=(50, 54, 58))
    out = Image.new("RGBA", (w + 30, h + 30), (0, 0, 0, 0)); sh = Image.new("RGBA", out.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([15, 25, w + 15, h + 25], 18, fill=(0, 0, 0, 90))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10))); m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], 18, fill=255)
    im = im.convert("RGBA"); im.putalpha(m); out.alpha_composite(im, (15, 15)); return out

def s_swap(lay, s, lt, tt):
    d = ImageDraw.Draw(lay); words = s["words"]; per = s["dur"] / len(words); k = min(int(lt / per), len(words) - 1); wl = lt - k * per
    kick = fx.text_img(s.get("kicker", "I build"), F("ui", 46), fg_at(tt)); fx.paste(lay, kick, 130 + kick.width / 2 - 40, H * 0.2, 1, 0, 1)
    f = F("title", s.get("size", 110)); a_in = fx.ease_out(wl / 0.22); a_out = 1 - fx.clamp01((wl - (per - 0.15)) / 0.15)
    im = fx.text_img(words[k], f, fg_at(tt)); x = 130 + im.width / 2 - 40; y = H * 0.2 + 95 + (1 - a_in) * 50
    fx.paste(lay, im, x, y, 1, 0, a_in * a_out)
    d = ImageDraw.Draw(lay); dot(d, x + im.width / 2 - 20, y - 18 - 30 * abs(math.sin(lt * 6)) * (1 - fx.clamp01(wl / 0.5)), 12)
    imgs = s.get("images") or [None] * s.get("cards", 3)
    for j, ip in enumerate(imgs):
        a = fx.ease_out((lt - 0.4 - j * 0.25) / 0.4)
        if a <= 0: continue
        c = card(ip, 560, 380, tt, j); fx.paste(lay, c, W * (0.32 + 0.18 * j), H * (0.58 + 0.06 * j) + (1 - a) * 300, 1, (j - 1) * 6, a)

def s_toggle(lay, s, lt, tt):
    d = ImageDraw.Draw(lay); p = fx.ease_io((lt - s["dur"] * 0.25) / 0.35); cx, cy, w, h = W / 2, H * 0.5, 300, 150
    d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], h / 2, fill=(tuple(int(a + (b - a) * p) for a, b in zip((210, 210, 206), C["green"]))) + (255,))
    kx = cx - w / 2 + h / 2 + (w - h) * p; d.ellipse([kx - h / 2 + 12, cy - h / 2 + 12, kx + h / 2 - 12, cy + h / 2 - 12], fill=(255, 255, 255, 255))
    lab = fx.text_img(s.get("label", "Dark mode"), F("ui", 50), fg_at(tt)); fx.paste(lay, lab, cx, cy - 170, 1, 0, 1)

def s_tech(lay, s, lt, tt):
    words = s["words"]; per = s["dur"] / len(words); k = min(int(lt / per), len(words) - 1); wl = lt - k * per; w = words[k]
    rnd = random.Random(int(lt * FPS)); sc = fx.clamp01(wl / 0.35)
    shown = "".join(ch if (j / max(len(w), 1)) < sc or ch == " " else rnd.choice("abcdefghijklmnopqrstuvwxyz#%&") for j, ch in enumerate(w))
    im = fx.text_img(shown, F("title", s.get("size", 150)), fg_at(tt)); fx.paste(lay, im, W / 2, H * 0.47, 1, 0, 1)
    d = ImageDraw.Draw(lay); dot(d, W / 2 + im.width / 2 - 20, H * 0.47 - 70, 12)
    kick = fx.text_img(s.get("kicker", "built with"), F("ui", 44), fg_at(tt)); fx.paste(lay, kick, W / 2, H * 0.47 - 150, 1, 0, 1)

def s_dots(lay, s, lt, tt):
    d = ImageDraw.Draw(lay); p = fx.ease_io(lt / (s["dur"] * 0.8)); steps = s.get("steps", [4, 64, 1024]) + [s["to"]]
    k = min(int(p * len(steps)), len(steps) - 1); n = int(round(steps[k])); g = max(8, min(int(math.sqrt(min(n, 9000)) * 5), 90))
    sp = W / (g + 1); r = max(1.5, sp * 0.18)
    for i in range(g):
        for j in range(int(H / sp)):
            x, y = (i + 1) * sp, (j + 0.5) * sp
            if abs(x - W / 2) < 260 + r and abs(y - H / 2) < 130 + r: continue
            d.ellipse([x - r, y - r, x + r, y + r], fill=fg_at(tt) + (230,))
    d.rectangle([W / 2 - 250, H / 2 - 120, W / 2 + 250, H / 2 + 120], fill=bg_at(tt) + (255,))
    num = fx.text_img(fmt(n) + (s.get("suffix", "") if k == len(steps) - 1 else ""), F("num", 120), fg_at(tt)); fx.paste(lay, num, W / 2, H / 2 - 20, 1, 0, 1)
    lab = fx.text_img(s.get("label", ""), F("ui", 40), fg_at(tt)); fx.paste(lay, lab, W / 2, H / 2 + 70, 1, 0, 1)

HT = {}
def s_halftone(img, s, lt, tt):
    if "src" not in HT:
        src = cv2.imread(P(s["image"])); src = fx.cover(src, W, H, 0.5, s.get("cy", 0.4)); HT["src"] = cv2.cvtColor(src, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    g = HT["src"]; cell = s.get("cell", 16); out = np.zeros((H, W, 3), np.uint8); out[:] = C["dark"][::-1]
    p = fx.ease_out(lt / 0.8); small = cv2.resize(g, (W // cell, H // cell), interpolation=cv2.INTER_AREA)
    for j in range(small.shape[0]):
        for i in range(small.shape[1]):
            r = small[j, i] * cell * 0.55 * p
            if r > 0.8: cv2.circle(out, (i * cell + cell // 2, j * cell + cell // 2), int(r), C["light_text"][::-1], -1, cv2.LINE_AA)
    fade = np.clip((np.arange(H, dtype=np.float32) - H * 0.62) / (H * 0.1), 0, 1)[:, None, None] * fx.ease_out((lt - 0.5) / 0.4)
    out = (out * (1 - 0.92 * fade)).astype(np.uint8)   # dark band under the title
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); a = fx.ease_out((lt - 0.6) / 0.4)
    ti = fx.text_img(s.get("title", ""), F("title", 96), C["light_text"]); fx.paste(lay, ti, W / 2, H * 0.78, 1, 0, a)
    if s.get("subtitle"): fx.paste(lay, fx.text_img(s["subtitle"], F("ui", 42), C["mute"]), W / 2, H * 0.78 + 90, 1, 0, fx.ease_out((lt - 0.9) / 0.4))
    d = ImageDraw.Draw(lay); dot(d, W / 2 + ti.width / 2 - 20, H * 0.78 - 50, 11)
    return fx.composite(out, lay)

FN = {"count": s_count, "hello": s_hello, "swap": s_swap, "toggle": s_toggle, "tech": s_tech, "dots": s_dots}
def frame(i):
    tt = i / FPS; s = max((x for x in scenes if x["t0"] <= tt + 1e-6), key=lambda x: x["t0"]); lt = tt - s["t0"]
    if s["type"] == "halftone": img = s_halftone(None, s, lt, tt)
    else:
        img = np.empty((H, W, 3), np.uint8); img[:] = bg_at(tt)[::-1]
        if s["type"] == "toggle" and dark_from and tt < dark_from + 0.25:   # circular wipe into dark
            r = max(0.0, (tt - (dark_from - 0.25)) / 0.5) * 2300
            if r > 0: cv2.circle(img, (W // 2, H // 2), int(r), C["dark"][::-1], -1)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); FN[s["type"]](lay, s, lt, tt); img = fx.composite(img, lay)
    if lt < 0.12 and s is not scenes[0]: img = fx.zoom(img, 1 + 0.06 * (1 - lt / 0.12))   # small punch on each cut
    return img

if PREVIEW:
    fx.sheet([frame(int((s["t0"] + s["dur"] * 0.7) * FPS)) for s in scenes], os.path.join(OUTD, "preview_sheet.jpg"), 4); sys.exit()
tmp = os.path.join(OUTD, "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for i in range(N): enc.write(frame(i))
enc.close()
mix = fx.Mix(DUR)
if plan.get("music"): mix.music(P(plan["music"]["path"]), plan["music"].get("start", 0), plan["music"].get("db", 0), 0.3, 1.0)
for s in scenes[1:]: mix.add(fx.load_audio(P(st["sfx"]["whoosh" if s["type"] in ("toggle", "halftone") else "click"])), s["t0"] - 0.03, st["sfx_db"])
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); mix.mux(tmp, out, st["lufs"]); print("wrote", out)
