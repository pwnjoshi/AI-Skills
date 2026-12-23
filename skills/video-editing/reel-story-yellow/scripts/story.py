"""story-yellow renderer: storytelling explainer look (study of a reference; not a copy of its assets).

Input : an ALREADY-CUT 9:16 talking-head video + voice, and a plan JSON with word-anchored beats.
Output: MP4 with word-by-word side captions (bold white + yellow handwritten glow keywords), comic speech
        bubbles, chapter pills, speed-line streaks, zoom-blur transitions, text on a curve, a comic panel
        layout on yellow halftone, dim/warm grades, SFX, -14 LUFS.

  python scripts/story.py PLAN.json --preview     # out/preview_sheet.jpg beside the plan (one still per beat)
  python scripts/story.py PLAN.json               # full render -> out/ beside the plan (or $REEL_OUT)
No visual timeline: timing = word anchors in the plan, look = style.json.
"""
import argparse, json, math, os, re, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ap = argparse.ArgumentParser()
ap.add_argument("plan"); ap.add_argument("--style", default=os.path.join(HERE, "style.json"))
ap.add_argument("--preview", action="store_true"); ap.add_argument("--retranscribe", action="store_true")
A = ap.parse_args()
PD, SD = os.path.dirname(os.path.abspath(A.plan)), os.path.dirname(os.path.abspath(A.style))
P = json.load(open(A.plan, encoding="utf-8")); S = json.load(open(A.style, encoding="utf-8"))
pp = fx.resolver(A.plan)    # plan paths: plan folder first, then the skill folder
sp = fx.resolver(A.style)   # style paths (SFX): style folder first, then the skill folder
W, H = S["size"]; FPS = S["fps"]
COL = {k: tuple(v) for k, v in S["colors"].items()}
def bgr(n): r, g, b = COL[n]; return (b, g, r)
FONTS = fx.Fonts(S["fonts"])
def font(kind, size): return FONTS(kind, size)

# output goes to out/ beside the plan (or $REEL_OUT); an existing name becomes the next free _vN
VIDEO, AUDIO = pp(P["video"]), pp(P.get("audio") or P["video"])
OUT = fx.free_path(os.path.join(fx.out_dir(A.plan), os.path.basename(P["out"])))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
DUR = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", AUDIO], capture_output=True, text=True).stdout)
NF = int(DUR * FPS)

# ---------------------------------------------------------------- words + beats
WJ = os.path.join(os.path.dirname(OUT), "words.json")
if A.retranscribe and os.path.exists(WJ): os.remove(WJ)
words = fx.transcribe(AUDIO, WJ)   # faster-whisper ($WHISPER_MODEL, default small.en), cached per voice file
norm = lambda w: re.sub(r"[^a-z0-9']", "", w.lower())
def find_word(tok, start=0):
    for i in range(start, len(words)):
        if norm(words[i]["w"]) == norm(tok): return i
    raise SystemExit(f"word '{tok}' not in transcript: {' '.join(w['w'] for w in words)}")
beats, k = [], 0
for b in P["beats"]:
    k = find_word(b["from"], max(k, b["wi"]) if isinstance(b.get("wi"), int) else k); beats.append(dict(b, t0=words[k]["t0"] - 0.04, wi=k)); k += 1
beats[0]["t0"] = 0.0
for i, b in enumerate(beats):
    b["t1"] = beats[i + 1]["t0"] if i + 1 < len(beats) else DUR
    for e in b.get("elements", []):
        e["t_on"] = (words[find_word(e["at"], b["wi"])]["t0"] - 0.05) if "at" in e else b["t0"] + e.get("delay", 0.04)
beat_at = lambda t: max(i for i, b in enumerate(beats) if b["t0"] <= t + 1e-6)
KEYS = {norm(x) for x in P.get("keywords", [])}

clamp01 = lambda x: min(max(x, 0.0), 1.0)
ease_out = lambda p: 1 - (1 - clamp01(p)) ** 3
ease_io = lambda p: clamp01(p) ** 2 * (3 - 2 * clamp01(p))
def back_out(p, s=1.9): p = clamp01(p) - 1; return p * p * ((s + 1) * p + s) + 1
S["face"].update({k: v for k, v in (P.get("face") or {}).items() if k in ("cx", "cy", "h")})   # optional per-plan face box
FX, FY, FH = S["face"]["cx"] * W, S["face"]["cy"] * H, S["face"]["h"] * H

# ---------------------------------------------------------------- picture
G = S["grade"]
def grade(img, kind):
    lut = np.clip((np.arange(256) - 128) * G["contrast"] + 128, 0, 255).astype(np.uint8)
    img = cv2.LUT(img, lut).astype(np.int16)
    img[..., 2] += G["warmth"]; img[..., 0] -= G["warmth"] // 2
    img = np.clip(img, 0, 255).astype(np.float32)
    if kind == "dim":
        yy, xx = np.mgrid[0:H:8, 0:W:8]
        m = np.exp(-(((xx - FX) / (W * 0.45)) ** 2 + ((yy - FY) / (H * 0.32)) ** 2))
        m = cv2.resize(m.astype(np.float32), (W, H))[..., None]
        img *= (1 - G["dim"]) + G["dim"] * m
    return img
def zoom_about(img, z, cx, cy):
    return cv2.warpAffine(img, np.float32([[z, 0, (1 - z) * cx], [0, z, (1 - z) * cy]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
ZB = S["zoom_blur"]
def zoom_blur(img, amt):
    acc = np.zeros_like(img, np.float32)
    for k in range(ZB["steps"]): acc += zoom_about(img, 1 + ZB["strength"] * amt * k / (ZB["steps"] - 1), FX, FY)
    return acc / ZB["steps"]
PN = S["panel"]
yy, xx = np.mgrid[0:H, 0:W]
d = PN["dot_px"]; rr = np.hypot((xx % d) - d / 2, (yy % d) - d / 2)
rad = d * (0.18 + 0.22 * yy / H)
HALF = np.where(rr < rad[..., None][..., 0], 0.82, 1.0)[..., None] * np.array(bgr(PN["bg"]), np.float32)
def panel_layout(img, lt):
    out = HALF.copy()
    sc = PN["scale"] * (0.92 + 0.08 * back_out(lt / 0.25)); rot = PN["rot"] * (1 + 0.5 * (1 - ease_out(lt / 0.3)))
    M = cv2.getRotationMatrix2D((W / 2, H / 2), rot, sc); M[1, 2] -= H * 0.03
    b = PN["border"]
    frame = cv2.copyMakeBorder(img[b * 2:H - b * 2, b * 2:W - b * 2], b, b, b, b, cv2.BORDER_CONSTANT, value=(0, 0, 0))
    frame = cv2.copyMakeBorder(frame, b, b, b, b, cv2.BORDER_CONSTANT, value=bgr("white"))
    mask = np.ones(frame.shape[:2], np.float32)
    shadow = cv2.warpAffine(mask, M + np.float32([[0, 0, 18], [0, 0, 22]]), (W, H))
    out *= (1 - 0.45 * cv2.GaussianBlur(shadow, (0, 0), 12))[..., None]
    wf = cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_LINEAR); wm = cv2.warpAffine(mask, M, (W, H))[..., None]
    return out * (1 - wm) + wf * wm

# ---------------------------------------------------------------- overlay helpers
def paste(layer, im, cx, cy, sc=1.0, rot=0.0, a=1.0):
    if a <= 0.01 or sc <= 0.02: return
    if abs(sc - 1) > 0.01: im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BICUBIC)
    if abs(rot) > 0.05: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if a < 0.999: im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    layer.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))
def text_img(text, f, fill, glow=None, glow_px=12, stroke=0, stroke_fill=None):
    bb = f.getbbox(text); pad = glow_px * 2 + stroke + 6
    im = Image.new("RGBA", (bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad), (0, 0, 0, 0))
    pos = (pad - bb[0], pad - bb[1])
    if glow:
        g = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(g).text(pos, text, font=f, fill=glow + (255,), stroke_width=4, stroke_fill=glow + (255,))
        g = g.filter(ImageFilter.GaussianBlur(glow_px)); im.alpha_composite(g); im.alpha_composite(g)
    ImageDraw.Draw(im).text(pos, text, font=f, fill=fill + (255,), stroke_width=stroke, stroke_fill=(stroke_fill or COL["black"]) + (255,))
    return im

SW = S["side_words"]
phrases, cur = [], []
for i, w in enumerate(words):
    cur.append(i)
    if len(cur) >= SW["max_words"] or re.search(r"[.,!?]$", w["w"]): phrases.append(cur); cur = []
if cur: phrases.append(cur)
WORD_IMG = {}
for i, w in enumerate(words):
    t = re.sub(r"[.,!?\"]+$", "", w["w"])
    WORD_IMG[i] = (text_img(t.lower(), font("hand", SW["key_size"]), COL["yellow"], glow=COL["yellow"], glow_px=SW["glow_px"])
                   if norm(t) in KEYS else text_img(t, font("bold", SW["size"]), COL["white"], stroke=3, glow=(0, 0, 0), glow_px=8))
def side_words(layer, t):
    for j, ph in enumerate(phrases):
        end = words[phrases[j + 1][0]]["t0"] - 0.02 if j + 1 < len(phrases) else words[ph[-1]]["t1"] + 0.5
        if not (words[ph[0]]["t0"] - 0.02 <= t < end): continue
        ims = [WORD_IMG[i] for i in ph]
        tot = sum(im.height for im in ims) + SW["line_gap"] * (len(ims) - 1)
        y = SW["y"] * H - tot / 2
        for n, (i, im) in enumerate(zip(ph, ims)):
            p = (t - words[i]["t0"] + 0.02) / SW["pop_s"]
            if p > 0:
                x = SW["x"] * W + im.width / 2 + (n % 2) * 26
                paste(layer, im, x, y + im.height / 2 + 14 * (1 - ease_out(p)), 1.25 - 0.25 * ease_out(p), 0, clamp01(p * 2))
            y += im.height + SW["line_gap"]

BU = S["bubble"]
def make_bubble(text, tail):
    f = font("comic", BU["size"]); lines = text.split("|")
    ims = [text_img(l, f, COL["black"]) for l in lines]
    tw = max(i.width for i in ims); th = sum(i.height for i in ims) - 30 * (len(ims) - 1)
    px, py = BU["pad"]; bw, bh = tw + 2 * px, th + 2 * py; o = BU["outline"]
    im = Image.new("RGBA", (bw + 160, bh + 160), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x0, y0 = 80, 50; cx = x0 + bw / 2
    tx = {"down-left": x0 + bw * 0.25, "down-right": x0 + bw * 0.75}.get(tail, cx)
    tip = (tx - 60 if "left" in tail else tx + 60, y0 + bh + 95)
    for grow, colr in ((o, COL["black"]), (0, COL["yellow"])):
        d.rounded_rectangle([x0 - grow, y0 - grow, x0 + bw + grow, y0 + bh + grow], radius=46, fill=colr + (255,))
        d.polygon([(tx - 34 - grow, y0 + bh - 6), (tx + 34 + grow, y0 + bh - 6), (tip[0], tip[1] + grow)], fill=colr + (255,))
    y = y0 + py - 14
    for l in ims: im.alpha_composite(l, (int(cx - l.width / 2), int(y))); y += l.height - 30
    return im
CH = S["chapter"]
def make_chapter(kicker, label):
    k = text_img(kicker, font("hand", CH["kicker_size"]), COL["yellow"], glow=COL["yellow"], glow_px=10)
    lt = text_img(label, font("bold", CH["label_size"]), COL["white"])
    pill = Image.new("RGBA", (lt.width + 30, lt.height + 6), (0, 0, 0, 0))
    ImageDraw.Draw(pill).rounded_rectangle([0, 10, pill.width - 1, pill.height - 10], radius=26, fill=COL["pill"] + (235,), outline=COL["white"] + (120,), width=3)
    pill.alpha_composite(lt, (15, 3))
    im = Image.new("RGBA", (max(k.width, pill.width + 40), k.height + pill.height - 30), (0, 0, 0, 0))
    im.alpha_composite(k, (0, 0)); im.alpha_composite(pill, (40, k.height - 30)); return im
CT = S["curve_text"]
def curve_text(layer, e, lt):
    f = font("bold", CT["size"]); txt = e["text"]; r = CT["radius"] * W
    n = len(txt); start = math.radians(e.get("start_deg", CT["start_deg"])); span = math.radians(e.get("span_deg", CT["span_deg"]))
    shown = int(lt / CT["char_s"])
    for i, ch in enumerate(txt[:shown]):
        if ch == " ": continue
        a = start + span * i / max(n - 1, 1)
        x, y = FX + r * math.cos(a), FY + r * math.sin(a)          # screen coords: positive sin = below the face
        word_key = norm(txt.split()[len(txt[:i + 1].split()) - 1]) in KEYS
        im = text_img(ch, f, COL["yellow"] if word_key else COL["white"], glow=(0, 0, 0), glow_px=6, stroke=2)
        dx, dy = -math.sin(a) * math.copysign(1, span), math.cos(a) * math.copysign(1, span)
        paste(layer, im, x, y, 1.0, -math.degrees(math.atan2(dy, dx)), 1.0)
SL = S["speed_lines"]
rng = np.random.default_rng(11)
LINES = [(rng.uniform(-1, 1), rng.uniform(0.08, 0.62), rng.uniform(*SL["len"]), rng.uniform(0.6, 1.4)) for _ in range(SL["count"])]
def speed_lines(layer, lt, fade):
    d = ImageDraw.Draw(layer)
    for side, yf, ln, spd in LINES:
        xx0 = (lt * SL["speed"] * spd + abs(side) * W) % (W * 0.55)
        x = FX - FH * 0.55 - xx0 if side < 0 else FX + FH * 0.55 + xx0
        y = yf * H; dirn = -1 if side < 0 else 1
        a = int(SL["alpha"] * fade * clamp01(1 - xx0 / (W * 0.55)))
        d.line([(x, y), (x + dirn * ln, y)], fill=COL["white"] + (a,), width=SL["width"])

SPR = {}
def element_sprite(e):
    key = id(e)
    if key not in SPR:
        SPR[key] = make_bubble(e["text"], e.get("tail", "down-left")) if e["type"] == "bubble" else make_chapter(e["kicker"], e["label"])
    return SPR[key]

# ---------------------------------------------------------------- frame
rngg = np.random.default_rng(5)
GRAIN = [cv2.resize(rngg.normal(0, 1, (H // 2, W // 2)).astype(np.float32), (W, H))[..., None] for _ in range(4)]
def frame(src, t, fi):
    i = beat_at(t); b = beats[i]; lt = t - b["t0"]; dur = b["t1"] - b["t0"]
    z0, z1 = b.get("zoom", [1.0, 1.06])
    img = zoom_about(src, z0 + (z1 - z0) * ease_io(lt / max(dur, 1e-3)), FX, FY)
    img = grade(img, b.get("grade", "color"))
    els = b.get("elements", [])
    for e in els:
        if e["type"] == "zoom_blur" and lt < ZB["dur"]: img = zoom_blur(img, (1 - lt / ZB["dur"]) ** 1.5)
    if b.get("layout") == "panel": img = panel_layout(img, lt)
    img = np.clip(img + GRAIN[fi % 4] * G["grain"], 0, 255)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ex = clamp01((lt - (dur - 0.08)) / 0.08)
    for e in els:
        el = t - e["t_on"]
        if el < 0: continue
        if e["type"] == "speed_lines": speed_lines(layer, el, clamp01(el / 0.15) * (1 - ex))
        elif e["type"] == "curve_text": curve_text(layer, e, el)
        elif e["type"] == "bubble":
            p = el / BU["pop_s"]
            paste(layer, element_sprite(e), e["x"] * W, e["y"] * H, (0.5 + 0.5 * back_out(p)) * (1 - 0.3 * ex), e.get("rot", 0) + 2 * math.sin(el * 5), clamp01(p * 3) * (1 - ex))
        elif e["type"] == "chapter":
            p = ease_out(el / CH["slide_s"]); sprt = element_sprite(e)
            paste(layer, sprt, W * 0.08 + sprt.width / 2 - (1 - p) * 700, CH["y"] * H, 1.0, 0, clamp01(p * 2) * (1 - ex))
    if SW["enabled"] and b.get("captions", True): side_words(layer, t)
    a = np.asarray(layer); al = a[..., 3:4].astype(np.float32) / 255
    return (img * (1 - al) + a[..., :3][..., ::-1] * al).astype(np.uint8)

VF = f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
def grab(t):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", VIDEO, "-frames:v", "1", "-vf", VF, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(H, W, 3)
if A.preview:
    ts = [min(b["t1"] - 0.05, b["t0"] + 0.7) for b in beats]
    ims = [cv2.resize(frame(grab(t), t, 0), (W // 3, H // 3)) for t in ts]
    for im, t in zip(ims, ts): cv2.putText(im, f"{t:.2f}s", (12, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 255, 255), 3)
    out = os.path.join(os.path.dirname(OUT), "preview_sheet.jpg"); cv2.imwrite(out, np.hstack(ims), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print("beats:", [(round(b["t0"], 2), b["from"]) for b in beats]); print(out); sys.exit()

tmpv = OUT.replace(".mp4", "_video.mp4")
dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", VIDEO, "-vf", VF, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", tmpv], stdin=subprocess.PIPE)
last = None
for fi in range(NF):
    buf = dec.stdout.read(W * H * 3)
    if len(buf) == W * H * 3: last = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    enc.stdin.write(frame(last, fi / FPS, fi).tobytes())
enc.stdin.close(); enc.wait(); dec.kill()

AU = dict(S["audio"]); SR = 48000
if P.get("music"): AU["music"] = pp(P["music"]["path"]); AU["music_start"] = P["music"].get("start", 0); AU["music_db"] = P["music"].get("db", AU.get("music_db", -24))
load = fx.load_audio   # a missing file gives silence plus a warning
mix = np.zeros((int(DUR * SR) + SR, 2), np.float32); v = load(AUDIO); mix[:len(v)] += v
def place(x, t, db):
    i = int(max(t, 0) * SR); n = min(len(x), len(mix) - i)
    if n > 0: mix[i:i + n] += x[:n] * 10 ** (db / 20) / (np.abs(x).max() + 1e-9)
if AU.get("music"):
    m = load(sp(AU["music"]), AU.get("music_start", 0), DUR)[:int(DUR * SR)]
    if len(m) > int(0.8 * SR): m[-int(0.8 * SR):] *= np.linspace(1, 0, int(0.8 * SR))[:, None]
    place(m, 0, AU["music_db"])
wh, po = load(sp(AU["whoosh"])), load(sp(AU["pop"]))
for b in beats:
    for e in b.get("elements", []):
        if e["type"] == "zoom_blur": place(wh, e["t_on"] - 0.1, AU["whoosh_db"])
        if e["type"] in ("bubble", "chapter"): place(po, e["t_on"], AU["pop_db"])
mix = mix[:int(DUR * SR)]; raw = OUT.replace(".mp4", "_mix.f32"); mix.tofile(raw)
meas = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", raw, "-af",
                       f"loudnorm=I={AU['lufs']}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
M = json.loads(meas[meas.rindex("{"):meas.rindex("}") + 1])
LN = (f"loudnorm=I={AU['lufs']}:TP=-1.5:LRA=11:measured_I={M['input_i']}:measured_TP={M['input_tp']}:measured_LRA={M['input_lra']}:"
      f"measured_thresh={M['input_thresh']}:offset={M['target_offset']}:linear=true,aresample=48000")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", raw, "-i", tmpv, "-af", LN, "-map", "1:v", "-map", "0:a",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", OUT], check=True)
os.remove(raw); os.remove(tmpv); print("wrote", OUT)
