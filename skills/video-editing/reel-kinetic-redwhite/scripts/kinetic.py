"""kinetic-redwhite renderer.

Input : an ALREADY-CUT 9:16 talking-head video + its voice track and a plan JSON (beats anchored to spoken words).
Output: an MP4 with red/white kinetic typography, punch zooms, repeated cropped face panels,
        colour / mono / red-pop / duotone treatments, word-timed captions and an SFX mix at -14 LUFS.

  python scripts/kinetic.py PLAN.json                       # full render -> out/ beside the plan (or $REEL_OUT)
  python scripts/kinetic.py PLAN.json --preview             # one still per beat -> out/preview_sheet.jpg
  python scripts/kinetic.py PLAN.json --style other.json    # swap look

There is no visual timeline: timing lives in the plan (word anchors) and style.json.
"""
import argparse, json, math, os, re, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ap = argparse.ArgumentParser()
ap.add_argument("plan")
ap.add_argument("--style", default=os.path.join(HERE, "style.json"))
ap.add_argument("--preview", action="store_true")
ap.add_argument("--retranscribe", action="store_true")
A = ap.parse_args()

PLAN_DIR = os.path.dirname(os.path.abspath(A.plan))
STYLE_DIR = os.path.dirname(os.path.abspath(A.style))
P = json.load(open(A.plan, encoding="utf-8"))
S = json.load(open(A.style, encoding="utf-8"))
pp = fx.resolver(A.plan)    # plan paths: plan folder first, then the skill folder
sp = fx.resolver(A.style)   # style paths (SFX): style folder first, then the skill folder
W, H = S["size"]; FPS = S["fps"]
COL = {k: tuple(v) for k, v in S["colors"].items() if isinstance(v, list)}   # RGB
def bgr(name): r, g, b = COL[name]; return (b, g, r)
FONTS = fx.Fonts(S["fonts"])
def font(kind, size): return FONTS(kind, size)

# output goes to out/ beside the plan (or $REEL_OUT); an existing name becomes the next free _vN
VIDEO, AUDIO = pp(P["video"]), pp(P.get("audio") or P["video"])
OUT = fx.free_path(os.path.join(fx.out_dir(A.plan), os.path.basename(P["out"])))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
DUR = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", AUDIO],
                           capture_output=True, text=True).stdout)
NF = int(DUR * FPS)

# ------------------------------------------------------------------ words
WJ = os.path.join(os.path.dirname(OUT), "words.json")
if A.retranscribe and os.path.exists(WJ): os.remove(WJ)
words = fx.transcribe(AUDIO, WJ)   # faster-whisper ($WHISPER_MODEL, default small.en), cached per voice file
def norm(w): return re.sub(r"[^a-z0-9']", "", w.lower())

# ------------------------------------------------------------------ beats
beats, k = [], 0
for b in P["beats"]:
    tgt = norm(b["from"])
    if isinstance(b.get("wi"), int) and b["wi"] >= k: k = b["wi"]
    while k < len(words) and norm(words[k]["w"]) != tgt: k += 1
    if k >= len(words): raise SystemExit(f"beat word '{b['from']}' not found in transcript: {[w['w'] for w in words]}")
    beats.append(dict(b, t0=words[k]["t0"] - 0.04)); k += 1
beats[0]["t0"] = 0.0
for i, b in enumerate(beats): b["t1"] = beats[i + 1]["t0"] if i + 1 < len(beats) else DUR
def beat_at(t): return max(i for i, b in enumerate(beats) if b["t0"] <= t + 1e-6)

# ------------------------------------------------------------------ helpers
def clamp01(x): return min(max(x, 0.0), 1.0)
def ease_out(p): p = clamp01(p); return 1 - (1 - p) ** 3
def ease_io(p): p = clamp01(p); return p * p * (3 - 2 * p)
def back_out(p, s=1.9): p = clamp01(p) - 1; return p * p * ((s + 1) * p + s) + 1

S["face"].update({k: v for k, v in (P.get("face") or {}).items() if k in ("cx", "cy", "h")})   # optional per-plan face box
FX, FY, FH = S["face"]["cx"] * W, S["face"]["cy"] * H, S["face"]["h"] * H
T = S["treatments"]
def curve(img, c):
    lut = np.clip((np.arange(256) - 128) * c + 128, 0, 255).astype(np.uint8)
    return cv2.LUT(img, lut)
def treat(img, kind):
    if kind == "mono":
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); g = curve(g, T["mono_contrast"])
        return cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
    if kind == "redpop":
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        hw = T["redpop_hue_width"]
        m = (((hsv[..., 0] < hw) | (hsv[..., 0] > 180 - hw)) & (hsv[..., 1] > T.get("redpop_min_sat", 120))).astype(np.float32)
        m = cv2.GaussianBlur(m, (0, 0), 2)[..., None]
        g = cv2.cvtColor(curve(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 1.25), cv2.COLOR_GRAY2BGR)
        hsv[..., 1] = np.clip(hsv[..., 1].astype(np.int16) * 1.4, 0, 255).astype(np.uint8)
        c = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
        return (c * m + g * (1 - m)).astype(np.uint8)
    if kind == "duotone":
        L = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
        L = clamp_arr = np.clip((L - 0.5) * 1.3 + 0.5, 0, 1)[..., None]
        c0, c1, c2 = [np.array(bgr(n), np.float32) for n in T["duotone"]]
        lo = c0 + (c1 - c0) * np.clip(L * 2, 0, 1); hi = c1 + (c2 - c1) * np.clip(L * 2 - 1, 0, 1)
        return np.where(L < 0.5, lo, hi).astype(np.uint8)
    # colour: gentle contrast + saturation
    img = curve(img, 1.12)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    hsv[..., 1] = np.clip(hsv[..., 1].astype(np.int16) * 1.12, 0, 255).astype(np.uint8)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)

def zoom_about(img, z, cx, cy):
    M = np.float32([[z, 0, (1 - z) * cx + (W / 2 - cx) * (z - 1) / z * 0], [0, z, (1 - z) * cy]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def crop_cell(src, cw, ch, factor, dy=0.0):
    """Crop around the face so the crop height = factor * face height, at the cell's aspect ratio."""
    h = FH * factor; w = h * cw / ch
    if w > W: w = W; h = w * ch / cw
    if h > H: h = H; w = h * cw / ch
    x0 = int(np.clip(FX - w / 2, 0, W - w)); y0 = int(np.clip(FY + dy * FH - h / 2, 0, H - h))
    return cv2.resize(src[y0:y0 + int(h), x0:x0 + int(w)], (cw, ch), interpolation=cv2.INTER_AREA)

PN = S["panels"]
def layout_panels3(src, b, lt):
    g = PN["gap"]; hs = (H - 2 * g) // 3
    out = (treat(src, "mono").astype(np.float32) * 0.45).astype(np.uint8)   # what the panels slide over
    trs = b.get("panel_treatments", [b["treatment"], "duotone" if b["treatment"] != "duotone" else "mono", b["treatment"]])
    for k, (fac, dy) in enumerate([(1.9, 0.05), (1.05, 0.0), (0.55, -0.12)]):
        cell = treat(crop_cell(src, W, hs, fac * (1 - 0.04 * lt), dy), trs[k % len(trs)])
        p = ease_out((lt - 0.05 * k) / PN["slide_s"]); off = int((1 - p) * W) * (1 if k % 2 == 0 else -1)
        y = k * (hs + g)
        if p <= 0: continue
        x0 = max(0, off); x1 = min(W, W + off)
        out[y:y + hs, x0:x1] = cell[:, x0 - off:x1 - off]
    for k in (1, 2): out[k * hs + (k - 1) * g:k * (hs + g)] = bgr("white")
    return out

def layout_grid(src, b, lt):
    g = PN["gap"]; cw, ch = (W - g) // 2, (H - g) // 2
    out = np.full((H, W, 3), bgr("red"), np.uint8)
    trs = b.get("panel_treatments", [b["treatment"], "mono", "redpop", b["treatment"]])
    for k, fac in enumerate([1.3, 0.75, 0.95, 0.55]):
        cell = treat(crop_cell(src, cw, ch, fac, -0.05 if k == 3 else 0), trs[k])
        p = back_out((lt - 0.045 * k) / PN["slide_s"])
        if p <= 0.01: continue
        sc = 0.6 + 0.4 * p
        c2 = cv2.resize(cell, (max(2, int(cw * sc)), max(2, int(ch * sc))))
        cx = (k % 2) * (cw + g) + cw // 2; cy = (k // 2) * (ch + g) + ch // 2
        x0, y0 = cx - c2.shape[1] // 2, cy - c2.shape[0] // 2
        xa, ya = max(0, x0), max(0, y0); xb, yb = min(W, x0 + c2.shape[1]), min(H, y0 + c2.shape[0])
        out[ya:yb, xa:xb] = c2[ya - y0:yb - y0, xa - x0:xb - x0]
    return out

# ------------------------------------------------------------------ text sprites
K = S["kinetic"]
def kin_line(text, style):
    f = font("heavy", K["size"]); bb = f.getbbox(text)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]; px, py = K["slab_pad"]
    w, h = tw + 2 * px + 24, th + 2 * py + 24
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    fill, slab, stroke = {"red_slab": ("white", "red", None), "white_slab": ("red", "white", None),
                          "black_slab": ("red", "black", None), "outline": ("white", None, "red")}[style]
    if slab: d.rectangle([12, 12, w - 12, h - 12], fill=COL[slab] + (255,))
    kw = dict(stroke_width=12, stroke_fill=COL[stroke] + (255,)) if stroke else {}
    if stroke:  # hard drop shadow so outline text reads on any frame
        d.text((12 + px - bb[0] + 9, 12 + py - bb[1] + 11), text, font=f, fill=COL["black"] + (200,), **dict(kw, stroke_fill=COL["black"] + (200,)))
    d.text((12 + px - bb[0], 12 + py - bb[1]), text, font=f, fill=COL[fill] + (255,), **kw)
    return im
for b in beats:
    kk = b.get("kinetic")
    b["sprites"] = [kin_line(s, kk["style"]) for s in kk["text"].split("|")] if kk else []

def paste(layer, im, cx, cy, sc, rot, a):
    if a <= 0.01 or sc <= 0.02: return
    if abs(sc - 1) > 0.01: im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BICUBIC)
    if abs(rot) > 0.05: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if a < 0.999: im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    layer.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

C = S["captions"]
CF = font("caption", C["size"])
chunks, cur = [], []
for i, w in enumerate(words):
    cur.append(i)
    if len(cur) >= C["max_words"] or re.search(r"[.,!?]$", w["w"]): chunks.append(cur); cur = []
if cur: chunks.append(cur)

def draw_captions(layer, t):
    if not C["enabled"]: return
    ci = None
    for j, ch in enumerate(chunks):
        end = words[chunks[j + 1][0]]["t0"] if j + 1 < len(chunks) else words[ch[-1]]["t1"] + 0.4
        if words[ch[0]]["t0"] - 0.03 <= t < min(end, words[ch[-1]]["t1"] + 0.6): ci = j
    if ci is None: return
    ch = chunks[ci]
    toks = [re.sub(r"[.,!?]+$", "", words[i]["w"]).upper() for i in ch]
    space = CF.getlength(" ")
    widths = [CF.getlength(s) for s in toks]; total = sum(widths) + space * (len(toks) - 1)
    im = Image.new("RGBA", (int(total) + 40, C["size"] + 60), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x = 20
    for i, s, wd in zip(ch, toks, widths):
        active = words[i]["t0"] - 0.03 <= t
        d.text((x, 20), s, font=CF, fill=COL[C["active"]] + (255,) if active and (i == ch[-1] or t < words[i + 1]["t0"] - 0.03) else COL["white"] + (255,),
               stroke_width=C["stroke"], stroke_fill=COL["black"] + (255,))
        x += wd + space
    p = (t - words[ch[0]]["t0"]) / 0.09
    paste(layer, im, W / 2, C["y"] * H, 1.12 - 0.12 * ease_out(p), 0, clamp01(p * 3))

def draw_kinetic(layer, b, lt):
    kk = b.get("kinetic")
    if not kk: return
    dur = b["t1"] - b["t0"]; n = len(b["sprites"])
    hs = [s.height for s in b["sprites"]]; tot = sum(hs) + K["line_gap"] * (n - 1)
    y = kk.get("y", K["y"]) * H - tot / 2
    ex = clamp01((lt - (dur - K["exit_s"])) / K["exit_s"])
    for k, spr in enumerate(b["sprites"]):
        p = (lt - 0.03 - k * K["stagger_s"]) / K["pop_in_s"]
        if p > 0:
            e = back_out(p)
            sc = (K["overshoot"] - (K["overshoot"] - 1) * e) * (1 + K["drift_scale_per_s"] * lt) * (1 - 0.35 * ex)
            rot = kk.get("rot", 0) + (K["spin_in_deg"] * (1 if k % 2 == 0 else -1)) * (1 - ease_out(p))
            paste(layer, spr, W / 2 + (18 if k % 2 else -18) * (n > 1), y + hs[k] / 2, sc, rot, clamp01(p * 3) * (1 - ex))
        y += hs[k] + K["line_gap"]

# ------------------------------------------------------------------ frame
rng = np.random.default_rng(5)
GRAIN = [cv2.resize(rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32), (W, H))[..., None] for _ in range(4)]
def frame(src, t, fi):
    i = beat_at(t); b = beats[i]; lt = t - b["t0"]; dur = b["t1"] - b["t0"]
    lay = b.get("layout", "full")
    if lay == "panels3": img = layout_panels3(src, b, lt)
    elif lay == "grid2x2": img = layout_grid(src, b, lt)
    else:
        z0, z1 = b.get("zoom", S["zoom"]["default"])
        if z0 > z1: z = z1 + (z0 - z1) * (1 - ease_out(lt / S["zoom"]["punch_ease_s"])) + 0.03 * lt
        else: z = z0 + (z1 - z0) * ease_io(lt / max(dur, 1e-3))
        img = treat(zoom_about(src, z, FX, FY), b["treatment"])
    if T["grain"]: img = np.clip(img.astype(np.float32) + GRAIN[fi % 4] * T["grain"], 0, 255).astype(np.uint8)
    if b.get("flash") and lt < S["flash_s"]:
        a = (1 - lt / S["flash_s"]) ** 2
        img = (img.astype(np.float32) * (1 - a) + np.array(bgr("white"), np.float32) * a).astype(np.uint8)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_kinetic(layer, b, lt); draw_captions(layer, t)
    a = np.asarray(layer); al = a[..., 3:4].astype(np.float32) / 255
    return (img * (1 - al) + a[..., :3][..., ::-1] * al).astype(np.uint8)

VF = f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
def grab(t):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", VIDEO, "-frames:v", "1", "-vf", VF,
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(H, W, 3)

if A.preview:
    ts = [b["t0"] + min(0.45, (b["t1"] - b["t0"]) * 0.6) for b in beats]
    ims = [cv2.resize(frame(grab(t), t, 0), (W // 3, H // 3)) for t in ts]
    for im, t in zip(ims, ts): cv2.putText(im, f"{t:.2f}s", (12, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 255, 255), 3)
    sheet = np.hstack(ims)
    out = os.path.join(os.path.dirname(OUT), "preview_sheet.jpg"); cv2.imwrite(out, sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print("beats:", [(round(b["t0"], 2), b["from"], b.get("layout")) for b in beats]); print(out); sys.exit()

# ------------------------------------------------------------------ video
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

# ------------------------------------------------------------------ audio
AU = dict(S["audio"]); SR = 48000
if P.get("music"): AU["music"] = pp(P["music"]["path"]); AU["music_start"] = P["music"].get("start", 0); AU["music_db"] = P["music"].get("db", AU.get("music_db", -24))
load = fx.load_audio   # a missing file gives silence plus a warning
mix = np.zeros((int(DUR * SR) + SR, 2), np.float32)
v = load(AUDIO) * 10 ** (AU["voice_gain_db"] / 20); mix[:len(v)] += v
def place(x, t, db):
    i = int(max(t, 0) * SR); n = min(len(x), len(mix) - i)
    if n > 0: mix[i:i + n] += x[:n] * 10 ** (db / 20) / (np.abs(x).max() + 1e-9)
if AU.get("music"):
    m = load(sp(AU["music"]), AU.get("music_start", 0), DUR); fade = np.linspace(1, 0, int(0.8 * SR))[:, None]
    if len(m) > len(fade): m[-len(fade):] *= fade
    place(m, 0, AU["music_db"])
wh = load(sp(AU["whoosh"])) if AU.get("whoosh") else None
po = load(sp(AU["pop"])) if AU.get("pop") else None
for i, b in enumerate(beats):
    if wh is not None and i > 0 and b.get("layout", "full") != beats[i - 1].get("layout", "full"): place(wh, b["t0"] - 0.12, AU["whoosh_db"])
    if po is not None and b.get("kinetic"): place(po, b["t0"] + 0.02, AU["pop_db"])
mix = mix[:int(DUR * SR)]
raw = OUT.replace(".mp4", "_mix.f32"); mix.astype(np.float32).tofile(raw)
meas = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", raw,
                       "-af", f"loudnorm=I={AU['lufs']}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
M = json.loads(meas[meas.rindex("{"):meas.rindex("}") + 1])
LN = (f"loudnorm=I={AU['lufs']}:TP=-1.5:LRA=11:measured_I={M['input_i']}:measured_TP={M['input_tp']}:"
      f"measured_LRA={M['input_lra']}:measured_thresh={M['input_thresh']}:offset={M['target_offset']}:linear=true")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", raw, "-i", tmpv,
                "-af", LN + ",aresample=48000", "-map", "1:v", "-map", "0:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
                "-shortest", "-movflags", "+faststart", OUT], check=True)
os.remove(raw); os.remove(tmpv)
print("wrote", OUT)
