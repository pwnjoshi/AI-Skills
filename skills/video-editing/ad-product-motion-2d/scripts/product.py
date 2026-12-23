"""product-motion-2d renderer: 2D product spec-ad motion graphics (no footage, no 3D).

Scenes from a plan JSON, each with elements: words, number, product, carousel, ui_card, type_box, swatches,
photo_fan, notify, logo. Product images are YOUR transparent PNG cutouts (test placeholders: scripts/make_placeholders.py).
  python scripts/product.py PLAN.json --preview     # out/preview_sheet.jpg beside the plan (one still per scene)
  python scripts/product.py PLAN.json               # full render with music + SFX at -14 LUFS -> out/ beside the plan (or $REEL_OUT)
No visual timeline: timing = scene durations + element start times in the plan.
"""
import argparse, json, math, os, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ap = argparse.ArgumentParser(); ap.add_argument("plan"); ap.add_argument("--style", default=os.path.join(HERE, "style.json"))
ap.add_argument("--preview", action="store_true"); A = ap.parse_args()
PD, SD = os.path.dirname(os.path.abspath(A.plan)), os.path.dirname(os.path.abspath(A.style))
P = json.load(open(A.plan, encoding="utf-8")); S = json.load(open(A.style, encoding="utf-8"))
pp = fx.resolver(A.plan)    # plan paths: plan folder first, then the skill folder
sp = fx.resolver(A.style)   # style paths (SFX): style folder first, then the skill folder
W, H = S["size"]; FPS = S["fps"]; MO = S["motion"]
COL = {k: tuple(v) for k, v in S["colors"].items()}
FONTS = fx.Fonts(S["fonts"])
def font(kind, size): return FONTS(kind, size)
OUTD = fx.out_dir(A.plan)   # renders go to out/ beside the plan (or $REEL_OUT)
clamp01 = lambda x: min(max(x, 0.0), 1.0)
ease_out = lambda p: 1 - (1 - clamp01(p)) ** 3
ease_io = lambda p: clamp01(p) ** 2 * (3 - 2 * clamp01(p))
def back_out(p, s=1.7): p = clamp01(p) - 1; return p * p * ((s + 1) * p + s) + 1
_img = {}
def load_img(p):
    if p not in _img: _img[p] = Image.open(pp(p)).convert("RGBA")
    return _img[p]
def shadowed(im):
    sh = S["shadow"]; pad = sh["blur"] * 2 + max(abs(v) for v in sh["offset"])
    out = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    a = im.getchannel("A").point(lambda v: v * sh["alpha"] // 255)
    s = Image.new("RGBA", im.size, (0, 0, 0, 255)); s.putalpha(a)
    out.alpha_composite(s, (pad + sh["offset"][0], pad + sh["offset"][1])); out = out.filter(ImageFilter.GaussianBlur(sh["blur"]))
    out.alpha_composite(im, (pad, pad)); return out
def paste(layer, im, cx, cy, sc=1.0, rot=0.0, a=1.0):
    if a <= 0.01 or sc <= 0.02: return
    if abs(sc - 1) > 0.01: im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BICUBIC)
    if abs(rot) > 0.05: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if a < 0.999: im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    layer.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))
def txt(text, f, fill):
    bb = f.getbbox(text); im = Image.new("RGBA", (bb[2] - bb[0] + 20, bb[3] - bb[1] + 20), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10 - bb[0], 10 - bb[1]), text, font=f, fill=fill + (255,)); return im
def ink_for(bg): return COL["paper"] if bg in ("dark", "orange_bg") else COL["ink"]

# ---------------------------------------------------------------- element painters (layer, element, local time, scene)
CACHE = {}
def words(L, e, t, sc):
    key = id(e)
    if key not in CACHE:
        ims = []
        for tok, fk, ck in e["tokens"]:
            col = ink_for(sc["bg"]) if ck == "ink" else COL[ck]
            ims.append(txt(tok, font(fk, int(e["size"] * (1.08 if fk == "script" else 1))), col))
        CACHE[key] = ims
    ims = CACHE[key]; gap = e["size"] * 0.22
    total = sum(i.width for i in ims) + gap * (len(ims) - 1); x = W / 2 - total / 2
    for k, im in enumerate(ims):
        p = (t - k * e.get("stagger", 0.2)) / MO["word_in_s"]
        if p > 0: paste(L, im, x + im.width / 2, e["y"] * H + MO["word_rise_px"] * (1 - ease_out(p)), 0.9 + 0.1 * ease_out(p), 0, clamp01(p * 1.5))
        x += im.width + gap
def number(L, e, t, sc):
    if t < 0: return
    v = int(round(e["value"] * ease_out(t / e.get("count", 0.01)))) if e.get("count") else e["value"]
    f = font("bold", e["size"]); s = str(v); bb = f.getbbox(s)
    w, h = bb[2] - bb[0] + 40, bb[3] - bb[1] + 40
    grad = np.zeros((h, w, 4), np.uint8); c0, c1 = np.array(COL["accent"]), np.array(COL["accent2"])
    g = np.linspace(0, 1, w)[None, :, None]; grad[..., :3] = (c0 * (1 - g) + c1 * g).astype(np.uint8)
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).text((20 - bb[0], 20 - bb[1]), s, font=f, fill=255)
    grad[..., 3] = np.asarray(m); im = Image.fromarray(grad, "RGBA")
    p = t / 0.28; paste(L, im, W / 2, e["y"] * H, 1.35 - 0.35 * back_out(p), 0, clamp01(p * 3))
def product(L, e, t, sc):
    p = t / MO["product_in_s"]
    if p <= 0: return
    key = (e["img"], e.get("scale", 1))
    if key not in CACHE:
        im = load_img(e["img"]); s = e.get("scale", 1); CACHE[key] = shadowed(im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS))
    dx = {"left": -W * 0.7, "right": W * 0.7, "bottom": 0}.get(e.get("from", "bottom"), 0)
    dy = H * 0.4 if e.get("from") == "bottom" else 0
    ep = ease_out(p); bob = math.sin(t * 2.2) * MO["float_px"]
    paste(L, CACHE[key], e["x"] * W + dx * (1 - ep), e["y"] * H + dy * (1 - ep) + bob, 1.0, e.get("rot", 0) * (1 - 0.6 * ep) + 18 * (1 - ep) * (1 if dx < 0 else -1), clamp01(p * 2))
def cursor(L, x, y, pressed):
    c = Image.new("RGBA", (70, 90), (0, 0, 0, 0)); d = ImageDraw.Draw(c)
    pts = [(8, 6), (8, 66), (24, 52), (36, 80), (48, 74), (36, 48), (58, 48)]
    d.polygon(pts, fill=COL["accent"] + (255,), outline=(255, 255, 255, 255)); d.line(pts + [pts[0]], fill=(255, 255, 255, 255), width=4)
    paste(L, c, x + 25, y + 38, 0.85 if pressed else 1.0)
def ripple(L, x, y, p):
    if not 0 < p < 1: return
    d = ImageDraw.Draw(L); r = 20 + 70 * ease_out(p); a = int(200 * (1 - p))
    d.ellipse([x - r, y - r, x + r, y + r], outline=COL["accent"] + (a,), width=6)
def ui_card(L, e, t, sc):
    p = t / 0.35
    if p <= 0: return
    w = int(e["w"] * W); f = font("ui_bold", 46); fc = font("ui", 40)
    chips = [txt(c, fc, COL["ink"]) for c in e["chips"]]
    h = 220; im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=36, fill=COL["card"] + (255,), outline=(225, 225, 225, 255), width=2)
    d.text((40, 30), e["title"], font=f, fill=COL["ink"] + (255,))
    x = 40
    for k, c in enumerate(chips):
        cw = c.width + 30; on = k == e.get("active", -1)
        d.rounded_rectangle([x, 120, x + cw, 180], radius=30, fill=(COL["ink"] if on else (238, 238, 236)) + (255,))
        d.text((x + 15, 128), e["chips"][k], font=fc, fill=(COL["paper"] if on else COL["ink"]) + (255,)); x += cw + 18
    paste(L, shadowed(im), e["x"] * W, e["y"] * H + 60 * (1 - ease_out(p)), 1.0, 0, clamp01(p * 2))
def carousel(L, e, t, sc):
    if t < 0: return
    n = len(e["imgs"]); key = id(e)
    if key not in CACHE:
        cards = []
        for ip, lab in zip(e["imgs"], e["labels"]):
            im = load_img(ip); s = e["scale"]; im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
            c = Image.new("RGBA", (im.width + 60, im.height + 120), (0, 0, 0, 0)); d = ImageDraw.Draw(c)
            d.rounded_rectangle([0, 0, c.width - 1, c.height - 1], radius=30, fill=(236, 235, 231, 255))
            c.alpha_composite(im, (30, 20)); d.text((30, c.height - 80), lab, font=font("ui", 36), fill=COL["mute"] + (255,))
            cards.append(c)
        CACHE[key] = cards
    cards = CACHE[key]; cw = cards[0].width + 30
    pick = e["pick"]; ct = e.get("click_t", 1.2)
    scroll = W * 0.8 * (1 - ease_out(t / 0.9))                      # slide in from right
    focus = ease_io((t - 0.6) / 0.6)                               # centre the picked card
    off = W / 2 - (pick * cw + cw / 2) * focus - (cw * 0.5) * (1 - focus) + scroll
    for k, c in enumerate(cards):
        sel = k == pick and t > ct
        x = off + k * cw + cw / 2; s = 1.0 + (0.12 * ease_out((t - ct) / 0.2) if k == pick and t > ct else 0)
        if sel:
            c = c.copy(); ImageDraw.Draw(c).rounded_rectangle([2, 2, c.width - 3, c.height - 3], radius=30, outline=COL["ink"] + (255,), width=6)
        paste(L, c, x, e["y"] * H, s, 0, clamp01(t / 0.3))
    tx, ty = W / 2 + 40, e["y"] * H + 60                               # cursor travels to the picked card
    cp = ease_io((t - (ct - 0.6)) / 0.55); sx, sy = W * 0.9, H * 0.9
    if t > ct - 0.7: cursor(L, sx + (tx - sx) * cp, sy + (ty - sy) * cp, ct < t < ct + 0.12); ripple(L, tx, ty, (t - ct) / 0.4)
def type_box(L, e, t, sc):
    if t < 0: return
    n = min(len(e["text"]), int(t * e.get("cps", 10))); s = e["text"][:n]
    f = font("script", e["size"]); bw, bh = int(W * 0.84), int(e["size"] * 1.6)
    cx, cy = W / 2, e["y"] * H; d = ImageDraw.Draw(L); x0, y0 = cx - bw / 2, cy - bh / 2
    a = int(255 * clamp01(t / 0.2)); c = (255, 255, 255, int(a * 0.7)); m = 34
    for (px, py, dx, dy) in [(x0, y0, 1, 1), (x0 + bw, y0, -1, 1), (x0, y0 + bh, 1, -1), (x0 + bw, y0 + bh, -1, -1)]:
        d.line([(px, py), (px + dx * m, py)], fill=c, width=4); d.line([(px, py), (px, py + dy * m)], fill=c, width=4)
    d.rectangle([x0, y0, x0 + bw, y0 + bh], outline=(255, 255, 255, int(a * 0.25)), width=2)
    tw = f.getlength(s) if s else 0
    if s: d.text((cx - tw / 2, cy), s, font=f, fill=COL["accent"] + (255,), anchor="lm")
    if int(t * 2.5) % 2 == 0: d.line([(cx + tw / 2 + 10, cy - e["size"] * 0.45), (cx + tw / 2 + 10, cy + e["size"] * 0.45)], fill=COL["accent"] + (255,), width=6)
def swatches(L, e, t, sc):
    p = t / 0.3
    if p <= 0: return
    n = len(e["colors"]); w, h = int(W * 0.7), 300
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=36, fill=COL["card"] + (255,))
    d.text((40, 28), e["title"], font=font("ui_bold", 42), fill=COL["ink"] + (255,))
    sw = (w - 80) // n
    ct = e.get("click_t", 1.0)
    for k, c in enumerate(e["colors"]):
        x = 40 + k * sw; up = 18 if (k == e["pick"] and t > ct) else 0
        d.rounded_rectangle([x + 10, 110 - up, x + sw - 10, 250 - up], radius=18, fill=COL[c] + (255,), outline=(200, 200, 200, 255), width=2)
    cx, cy = e["x"] * W, e["y"] * H
    paste(L, im, cx, cy + 50 * (1 - ease_out(p)), 1.0, 0, clamp01(p * 2))
    tx = cx - w / 2 + 40 + e["pick"] * sw + sw / 2; ty = cy + 40
    cp = ease_io((t - (ct - 0.5)) / 0.45)
    if t > ct - 0.6: cursor(L, cx + w * 0.4 + (tx - cx - w * 0.4) * cp, cy + 260 + (ty - cy - 260) * cp, ct < t < ct + 0.12); ripple(L, tx, ty, (t - ct) / 0.4)
def photo_fan(L, e, t, sc):
    key = id(e)
    if key not in CACHE:
        cards = []
        for ip, bk in zip(e["imgs"], e["bgs"]):
            im = load_img(ip).resize((360, 396), Image.LANCZOS)
            c = Image.new("RGBA", (420, 520), (255, 255, 255, 255)); ImageDraw.Draw(c).rectangle([20, 20, 400, 470], fill=COL[bk] + (255,))
            c.alpha_composite(im, (30, 60)); cards.append(shadowed(c))
        CACHE[key] = cards
    for k, c in enumerate(CACHE[key]):
        p = (t - 0.18 * k) / 0.35
        if p <= 0: continue
        ang = (k - 1) * 11 * ease_out(p); x = W / 2 + (k - 1) * 250 * ease_out(p)
        paste(L, c, x, e["y"] * H + 300 * (1 - ease_out(p)), 1.0, -ang, clamp01(p * 2))
def notify(L, e, t, sc):
    p = t / 0.3
    if p <= 0: return
    key = id(e)
    if key not in CACHE:
        w, h = int(W * 0.8), 170; im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=40, fill=COL["card"] + (255,))
        th = load_img(e["img"]).resize((110, 121), Image.LANCZOS); im.alpha_composite(th, (30, 24))
        d.text((170, 34), e["title"], font=font("ui_bold", 46), fill=COL["ink"] + (255,))
        d.ellipse([170 + font("ui_bold", 46).getlength(e["title"]) + 16, 52, 170 + font("ui_bold", 46).getlength(e["title"]) + 34, 70], fill=COL["accent"] + (255,))
        d.text((170, 96), e["sub"], font=font("ui", 34), fill=COL["mute"] + (255,))
        d.rounded_rectangle([w - 110, 50, w - 40, 120], radius=18, fill=(92, 184, 92, 255))
        CACHE[key] = shadowed(im)
    paste(L, CACHE[key], W / 2 + W * (1 - back_out(p)), e["y"] * H, 1.0, 0, clamp01(p * 2))
def logo(L, e, t, sc):
    if t < 0: return
    key = id(e)
    if key not in CACHE:
        CACHE[key] = (txt(e["text"], font("logo", e["size"]), ink_for(sc["bg"])), txt(e["tagline"], font("script", int(e["size"] * 0.42)), COL["accent"]))
    wm, tg = CACHE[key]
    p = ease_out(t / 0.45); w = int(wm.width * p)                   # left-to-right wipe
    if w > 2: L.alpha_composite(wm.crop((0, 0, w, wm.height)), (int(W / 2 - wm.width / 2), int(e["y"] * H - wm.height / 2)))
    q = ease_io((t - 0.55) / 0.7); w2 = int(tg.width * q)            # tagline "write-on" (clip reveal)
    ty = e["y"] * H + wm.height * 0.62
    if w2 > 2: L.alpha_composite(tg.crop((0, 0, w2, tg.height)), (int(W / 2 - tg.width / 2), int(ty)))
    s = ease_io((t - 0.35) / 0.5)                                    # swoosh under the wordmark
    if s > 0:
        pts = [(W / 2 - wm.width * 0.42 + wm.width * 0.84 * u, e["y"] * H + wm.height * 0.48 + 26 * math.sin(u * math.pi) - 10 * u) for u in np.linspace(0, s, 40)]
        ImageDraw.Draw(L).line(pts, fill=COL["accent"] + (255,), width=10, joint="curve")
PAINT = dict(words=words, number=number, product=product, ui_card=ui_card, carousel=carousel, type_box=type_box,
             swatches=swatches, photo_fan=photo_fan, notify=notify, logo=logo)

# ---------------------------------------------------------------- timeline
t = 0.0
for s in P["scenes"]: s["t0"] = t; t += s["dur"]
DUR = t; NF = int(round(DUR * FPS))
BGS = {}
def bg(name):
    if name not in BGS:
        c = np.array(COL[name][::-1], np.float32); yy, xx = np.mgrid[0:H, 0:W]
        v = 1 - 0.10 * np.clip(np.hypot((xx - W / 2) / W, (yy - H / 2) / H) * 1.6 - 0.2, 0, 1)
        BGS[name] = np.clip(c * v[..., None], 0, 255).astype(np.uint8)
    return BGS[name]
def frame(tt):
    i = max(k for k, s in enumerate(P["scenes"]) if s["t0"] <= tt + 1e-6); sc = P["scenes"][i]; lt = tt - sc["t0"]
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for e in sc["elements"]: PAINT[e["type"]](L, e, lt - e.get("t", 0), sc)
    z = 1 + MO["scene_push"] * lt / sc["dur"]
    if abs(z - 1) > 1e-3: L = L.resize((int(W * z), int(H * z)), Image.BICUBIC).crop((int((W * z - W) / 2), int((H * z - H) / 2), int((W * z - W) / 2) + W, int((H * z - H) / 2) + H))
    a = np.asarray(L); al = a[..., 3:4].astype(np.float32) / 255
    img = (bg(sc["bg"]) * (1 - al) + a[..., :3][..., ::-1] * al).astype(np.uint8)
    if sc.get("whip") and lt < MO["whip_s"]:                       # whip-in: horizontal blur + slide
        amt = (1 - lt / MO["whip_s"]) ** 1.5; k = int(3 + 120 * amt)
        img = cv2.blur(img, (k, 1)); img = np.roll(img, int(-160 * amt), axis=1)
    return img

if A.preview:
    ts = [s["t0"] + s["dur"] * 0.75 for s in P["scenes"]]
    ims = [cv2.resize(frame(x), (W // 3, H // 3)) for x in ts]
    for im, x in zip(ims, ts): cv2.putText(im, f"{x:.2f}s", (12, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 160, 255), 3)
    out = os.path.join(OUTD, "preview_sheet.jpg"); cv2.imwrite(out, np.hstack(ims), [cv2.IMWRITE_JPEG_QUALITY, 88]); print(out); sys.exit()


OUT = fx.free_path(os.path.join(OUTD, os.path.basename(P["out"])))   # never overwrite: an existing name becomes the next free _vN
tmpv = OUT.replace(".mp4", "_video.mp4")
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", tmpv], stdin=subprocess.PIPE)
for fi in range(NF): enc.stdin.write(frame(fi / FPS).tobytes())
enc.stdin.close(); enc.wait()

AU = dict(S["audio"]); SR = 48000
if P.get("music"): AU["music"] = pp(P["music"]["path"]); AU["music_start"] = P["music"].get("start", 0); AU["music_db"] = P["music"].get("db", AU.get("music_db", -24))
load = fx.load_audio   # a missing file gives silence plus a warning
mix = np.zeros((int(DUR * SR) + SR, 2), np.float32)
def place(x, t, db, norm=True):
    i = int(max(t, 0) * SR); n = min(len(x), len(mix) - i)
    if n > 0: mix[i:i + n] += x[:n] * 10 ** (db / 20) / ((np.abs(x).max() + 1e-9) if norm else 1)
if AU.get("music") and os.path.exists(sp(AU["music"])):
    m = load(sp(AU["music"]), AU.get("music_start", 0), DUR); f = int(1.0 * SR)
    if len(m) > f + int(0.3 * SR): m[-f:] *= np.linspace(1, 0, f)[:, None]; m[:int(0.3 * SR)] *= np.linspace(0, 1, int(0.3 * SR))[:, None]
    place(m, 0, AU["music_db"])
elif AU.get("music"): print("music not found, skipped:", AU["music"])
wh, po, cl = load(sp(AU["whoosh"])), load(sp(AU["pop"])), load(sp(AU["click"]))
for s in P["scenes"]:
    if s.get("whip"): place(wh, s["t0"] - 0.08, AU["whoosh_db"])
    for e in s["elements"]:
        t0 = s["t0"] + e.get("t", 0)
        if e["type"] in ("number", "product", "notify", "logo"): place(po, t0, AU["pop_db"])
        if e["type"] in ("carousel", "swatches"): place(cl, t0 + e.get("click_t", 1.0), AU["click_db"])
mix = mix[:int(DUR * SR)]; raw = OUT.replace(".mp4", "_mix.f32"); mix.tofile(raw)
meas = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", raw, "-af",
                       f"loudnorm=I={AU['lufs']}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
M = json.loads(meas[meas.rindex("{"):meas.rindex("}") + 1])
LN = (f"loudnorm=I={AU['lufs']}:TP=-1.5:LRA=11:measured_I={M['input_i']}:measured_TP={M['input_tp']}:measured_LRA={M['input_lra']}:"
      f"measured_thresh={M['input_thresh']}:offset={M['target_offset']}:linear=true,aresample=48000")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", raw, "-i", tmpv, "-af", LN, "-map", "1:v", "-map", "0:a",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", OUT], check=True)
os.remove(raw); os.remove(tmpv); print("wrote", OUT)
