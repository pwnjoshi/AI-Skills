"""Screen-recording tutorial callouts (9:16).

A screen recording (video) or a tall screenshot (scrolled) sits in a rounded "screen" window on a blurred, darkened fill of
itself. On chosen moments (seconds, or a spoken word when a voice track is given) the camera punches in on a region and a red
rounded callout box is drawn on around it (perimeter draw-on, scale-in, slight hand-drawn wobble, outside dimmed) with a short
red label pill. A numbered step chip sits on top, word-timed captions from the voice at the bottom (key words on red pills),
and an optional round face bubble cut from a talking-head video that moves out of the way of callouts.

Usage: python scripts/callouts.py PLAN.json [--preview]   (renders go to out/ beside the plan, or $REEL_OUT)
PLAN: {"screen": {"src": png/jpg/mp4/mov, "ss": start s (video), "scroll": [[t, 0..1], ...] (tall images), "tag": "small source tag"},
       "voice": wav (optional), "seconds": optional, "accent": [caption words],
       "face": {"src": talking-head video, "cx", "cy", "h", "side": "right"|"left"} (optional),
       "steps": [{"at": "word" | "t": s, "text": "Open settings"}],
       "callouts": [{"at": "word#2" | "t": s, "box": [x, y, w, h] (source pixels, or 0-1 fractions), "label": "Save",
                     "dur": s, "zoom": true|false|factor, "spot": true|false}],
       "music": {"path", "start", "db"}, "screen_audio": false, "out"}"""
import json, math, os, re, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

plan = json.load(open(sys.argv[1], encoding="utf-8")); PREVIEW = "--preview" in sys.argv
st = json.load(open(os.path.join(HERE, "style.json"), encoding="utf-8"))
OUTD = os.path.dirname(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); os.makedirs(OUTD, exist_ok=True)
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"]); C = {k: tuple(v) for k, v in st["colors"].items()}
P = fx.resolver(sys.argv[1])
SC, CAM, CO, STP, TAG, BU, CA = st["screen"], st["camera"], st["callout"], st["step"], st["tag"], st["bubble"], st["captions"]

# ---------------------------------------------------------------- sources, duration, words
scr = plan["screen"]; spath = P(scr["src"])
if not os.path.exists(spath): raise SystemExit("screen source not found: " + spath)
IS_IMG = spath.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp"))
voice = P(plan["voice"]) if plan.get("voice") else None
if voice and not os.path.exists(voice): raise SystemExit("voice not found: " + voice)

def probe_wh(p):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation",
                        "-of", "json", p], capture_output=True, text=True).stdout
    s = json.loads(o)["streams"][0]; w, h = s["width"], s["height"]
    rot = next((abs(int(float(d.get("rotation", 0)))) for d in s.get("side_data_list", []) if "rotation" in d), 0)
    return (h, w) if rot in (90, 270) else (w, h)

if IS_IMG:
    page = cv2.imread(spath, cv2.IMREAD_COLOR)
    if page is None: raise SystemExit("cannot read image " + spath)
    OW, OH = page.shape[1], page.shape[0]
    if page.shape[1] > 2400: page = cv2.resize(page, (2400, int(page.shape[0] * 2400 / page.shape[1])), interpolation=cv2.INTER_AREA)
    SW, SH = page.shape[1], page.shape[0]
else:
    OW, OH = probe_wh(spath); k = min(1.0, 1920 / max(OW, OH)); SW, SH = int(OW * k) // 2 * 2, int(OH * k) // 2 * 2   # cap decode size
KX, KY = SW / OW, SH / OH   # callout boxes are given in the ORIGINAL source pixels

if plan.get("seconds"): DUR = float(plan["seconds"])
elif voice: DUR = fx.duration(voice)
elif not IS_IMG: DUR = fx.duration(spath) - float(scr.get("ss", 0))
else: raise SystemExit('a screenshot with no voice needs "seconds"')
N = int(DUR * FPS)
words = fx.transcribe(voice, os.path.join(OUTD, "words.json")) if voice else []
words = [w for w in words if w["t0"] < DUR]
order = [fx.norm(w["w"]) for w in words]; accent = {fx.norm(w) for w in plan.get("accent", [])}

def when(e, what):
    """time of a step/callout: "t" seconds, or "at" spoken word ("word#2" or "nth")"""
    if "t" in e and e["t"] not in (None, ""):
        t = float(e["t"])
        if not 0 <= t < DUR: raise SystemExit(f'{what} at {t:g} s is outside the {DUR:.1f} s video')
        return t
    if not e.get("at"): raise SystemExit(f'{what} needs "t" (seconds) or "at" (a spoken word)')
    if not voice: raise SystemExit(f'{what} is timed on the word "{e["at"]}" but there is no voice track; use "t" seconds')
    word, _, nth = str(e["at"]).partition("#"); nth = int(nth or e.get("nth", 1)); n = fx.norm(word)
    hits = [k for k, x in enumerate(order) if x == n]
    if len(hits) < nth: raise SystemExit(f'"{e["at"]}" is said {len(hits)} time(s) in the first {DUR:.1f} s, not {nth}. Spoken: ' + " ".join(w["w"] for w in words[:80]))
    return words[hits[nth - 1]]["t0"]

# ---------------------------------------------------------------- screen box (adapts to the source aspect)
bx, by, bw, bh = SC["x"], SC["y"], SC["w"], SC["max_h"]
SCROLL = IS_IMG and SH * bw / SW > bh + 1
if not SCROLL:
    if SH * bw / SW <= bh: nh = int(SH * bw / SW); by += (bh - nh) // 2; bh = nh          # wide: shorter box, centred
    else: nw = int(SW * bh / SH); bx += (bw - nw) // 2; bw = nw                          # tall video: narrower box
S0 = bw / SW
keys = scr.get("scroll") or [[0, 0]]
def scroll_y(t):
    if not SCROLL: return SH / 2
    f = keys[-1][1] if t >= keys[-1][0] else keys[0][1]
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t0 <= t <= t1: f = a + (b - a) * fx.ease_io((t - t0) / max(t1 - t0, 1e-3)); break
    vh = bh / S0; return vh / 2 + fx.clamp01(f) * (SH - vh)

def clamp_cam(cx, cy, s):
    hw, hh = bw / (2 * s), bh / (2 * s)
    cx = SW / 2 if SW <= 2 * hw else min(max(cx, hw), SW - hw)
    cy = SH / 2 if SH <= 2 * hh else min(max(cy, hh), SH - hh)
    return cx, cy, s

# ---------------------------------------------------------------- steps + callouts
steps = []
for k, e in enumerate(plan.get("steps", [])):
    txt = (e.get("text") or "").strip()
    steps.append({"t": when(e, f"step {k + 1}"), "text": txt})
steps.sort(key=lambda e: e["t"])
for k, e in enumerate(steps): e["n"] = k + 1; e["t1"] = steps[k + 1]["t"] if k + 1 < len(steps) else DUR + 1

callouts = []
for k, e in enumerate(plan.get("callouts", [])):
    b = [float(v) for v in e.get("box", [])]
    if len(b) != 4: raise SystemExit(f'callout {k + 1} needs "box": [x, y, w, h]')
    if all(v <= 1.0 for v in b): b = [b[0] * OW, b[1] * OH, b[2] * OW, b[3] * OH]
    if b[2] < 4 or b[3] < 4: raise SystemExit(f"callout {k + 1}: box is too small ({b[2]:.0f} x {b[3]:.0f} px)")
    if b[0] < -1 or b[1] < -1 or b[0] + b[2] > OW + 1 or b[1] + b[3] > OH + 1: raise SystemExit(f"callout {k + 1}: box {[round(v) for v in b]} is outside the {OW}x{OH} source")
    x, y, w, h = b[0] * KX, b[1] * KY, b[2] * KX, b[3] * KY
    t0 = when(e, f"callout {k + 1}") - CO["lead"]
    z = e.get("zoom", CAM["default_zoom"])
    zf = CAM["max_zoom"] if z is True else (float(z) if z not in (False, None, 0) else 1.0)
    s = S0
    if zf > 1: s = max(S0, min(S0 * zf, bw * CAM["zoom_fill"] / w, bh * CAM["zoom_fill"] / h))
    label = (e.get("label") or "").strip()
    if len(label) > 32: print(f"note: callout {k + 1} label is long ({len(label)} chars); it will shrink to fit")
    callouts.append({"t0": max(0.0, t0), "dur": float(e.get("dur") or CO["dur"]), "box": (x, y, w, h), "label": label,
                     "cam": clamp_cam(x + w / 2, y + h / 2, s), "zoom": s > S0 * 1.05, "spot": e.get("spot", CO["spot_default"]), "seed": k * 7.3})
callouts.sort(key=lambda c: c["t0"])
for k, c in enumerate(callouts):
    c["t1"] = min(c["t0"] + c["dur"], DUR)
    if k + 1 < len(callouts) and callouts[k + 1]["t0"] - 0.05 < c["t1"]: c["t1"] = callouts[k + 1]["t0"] - 0.05
    if c["t1"] - c["t0"] < 0.5: print(f"warning: callout {k + 1} (\"{c['label']}\") is on screen only {c['t1'] - c['t0']:.2f} s (the next callout starts right after)")
callouts = [c for c in callouts if c["t1"] > c["t0"] + 0.1]

# camera segments: (start, end, target-or-None). Callouts closer than chain_gap go straight to the next target.
segs = []; t = 0.0
for k, c in enumerate(callouts):
    if c["t0"] - CAM["move"] * 0.6 > t: segs.append([t, c["t0"] - CAM["move"] * 0.6, None])
    start = max(t, c["t0"] - CAM["move"] * 0.6)
    nxt = callouts[k + 1]["t0"] - CAM["move"] * 0.6 if k + 1 < len(callouts) else None
    end = nxt if (nxt is not None and nxt - c["t1"] < CAM["chain_gap"]) else c["t1"]
    segs.append([start, end, c]); t = end
segs.append([t, DUR + 1, None])
def target(sg, t): return sg[2]["cam"] if sg[2] else (SW / 2, scroll_y(t), S0)
def cam_at(t):
    for k, sg in enumerate(segs):
        if sg[0] <= t < sg[1] or k == len(segs) - 1:
            cur = target(sg, t)
            if k == 0: return clamp_cam(*cur)
            prev = target(segs[k - 1], sg[0]); p = fx.ease_io((t - sg[0]) / CAM["move"])
            s = math.exp(math.log(prev[2]) + (math.log(cur[2]) - math.log(prev[2])) * p)
            return clamp_cam(prev[0] + (cur[0] - prev[0]) * p, prev[1] + (cur[1] - prev[1]) * p, s)

# ---------------------------------------------------------------- static pieces
def rmask(w, h, r):
    m = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], r * 2, fill=255)
    return np.asarray(m.resize((w, h), Image.LANCZOS)).astype(np.float32)[..., None] / 255
BOX_M = rmask(bw, bh, SC["radius"])
shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sm = Image.new("L", (W, H), 0)
ImageDraw.Draw(sm).rounded_rectangle([bx, by + 10, bx + bw, by + bh + 14], SC["radius"], fill=SC["shadow_alpha"])
shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(SC["shadow_px"])))
SHADOW = np.asarray(shadow)[..., 3:4].astype(np.float32) / 255
BORDER = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ImageDraw.Draw(BORDER).rounded_rectangle([bx, by, bx + bw - 1, by + bh - 1], SC["radius"], outline=C["box_border"] + (SC["border_alpha"],), width=SC["border"])

def fill_from(img):
    """blurred, darkened cover of the frame (cheap: computed at 1/4 size)"""
    small = fx.cover(img, W // 4, H // 4); small = cv2.GaussianBlur(small, (0, 0), SC["fill_blur"] / 4)
    return cv2.resize((small * SC["fill_dim"]).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR)
FILL = fill_from(page[: int(SW * 16 / 9)]) if IS_IMG else None

# face bubble
face = plan.get("face"); FS = None
if face:
    fp = P(face["src"])
    if not os.path.exists(fp): raise SystemExit("face video not found: " + fp)
    FW, FH = 540, 960; FS = fx.Stream(fp, FW, FH, FPS)
    D = BU["d"]; side = int(min(FW, face.get("h", 0.3) * FH * BU["zoom"]))
    fcx = min(max(face.get("cx", 0.5) * FW, side / 2), FW - side / 2); fcy = min(max(face.get("cy", 0.4) * FH, side / 2), FH - side / 2)
    FBOX = (int(fcx - side / 2), int(fcy - side / 2), side)
    cm = Image.new("L", (D * 3, D * 3), 0); ImageDraw.Draw(cm).ellipse([0, 0, D * 3 - 1, D * 3 - 1], fill=255)
    CIRC = cm.resize((D, D), Image.LANCZOS)
    RING = Image.new("RGBA", (D + 60, D + 60), (0, 0, 0, 0)); rd = ImageDraw.Draw(RING)
    sh = Image.new("L", RING.size, 0); ImageDraw.Draw(sh).ellipse([30, 38, 30 + D, 38 + D], fill=150)
    RING.putalpha(sh.filter(ImageFilter.GaussianBlur(12)))
    rd = ImageDraw.Draw(RING); rd.ellipse([30 - BU["ring"] / 2, 30 - BU["ring"] / 2, 30 + D + BU["ring"] / 2, 30 + D + BU["ring"] / 2], outline=C["ring"] + (255,), width=BU["ring"])
    home = face.get("side", BU["side"])
    POS = {"right": (bx + bw - BU["inset_x"], by + bh - BU["inset_y"]), "left": (bx + BU["inset_x"], by + bh - BU["inset_y"])}
    other = {"right": "left", "left": "right"}

env = None
if voice:
    aud = fx.load_audio(voice).mean(1); hop = fx.SR // FPS; aud = np.pad(aud, (0, max(0, (N + 2) * hop - len(aud))))
    env = np.array([np.sqrt(np.mean(aud[i * hop:(i + 1) * hop] ** 2)) for i in range(N + 1)]); env /= env.max() + 1e-9
    env = np.convolve(env, np.ones(5) / 5, "same")

# ---------------------------------------------------------------- callout geometry
def out_rect(c, cam):
    cx, cy, s = cam; x, y, w, h = c["box"]
    X0 = bx + bw / 2 + (x - cx) * s; Y0 = by + bh / 2 + (y - cy) * s
    return X0, Y0, X0 + w * s, Y0 + h * s

def rr_points(x0, y0, x1, y1, r, n=160):
    """points along a rounded rect, clockwise from the top-left corner's end"""
    r = max(2, min(r, (x1 - x0) / 2, (y1 - y0) / 2)); per = 2 * (x1 - x0 + y1 - y0 - 4 * r) + 2 * math.pi * r; pts = []
    for i in range(n + 1):
        d = per * i / n
        for (ax, ay, bx_, by_, arc) in ((x0 + r, y0, x1 - r, y0, (x1 - r, y0 + r, -90)), (x1, y0 + r, x1, y1 - r, (x1 - r, y1 - r, 0)),
                                        (x1 - r, y1, x0 + r, y1, (x0 + r, y1 - r, 90)), (x0, y1 - r, x0, y0 + r, (x0 + r, y0 + r, 180))):
            L = math.hypot(bx_ - ax, by_ - ay)
            if d <= L: pts.append((ax + (bx_ - ax) * d / max(L, 1e-6), ay + (by_ - ay) * d / max(L, 1e-6))); break
            d -= L; A = math.pi / 2 * r
            if d <= A:
                cx_, cy_, a0 = arc; a = math.radians(a0 + 90 * d / A); pts.append((cx_ + r * math.cos(a), cy_ + r * math.sin(a))); break
            d -= A
        else: pts.append((x0 + r, y0))
    return pts

LABC = {}
def label_img(text, maxw):
    key = (text, int(maxw))
    if key not in LABC:
        size = CO["label_size"]; f = F("label", size)
        while f.getlength(text) + 2 * CO["label_pad"][0] > maxw and size > 22: size -= 2; f = F("label", size)
        bb = f.getbbox(text); px, py = CO["label_pad"]; w, h = int(bb[2] - bb[0] + 2 * px), int(bb[3] - bb[1] + 2 * py)
        im = Image.new("RGBA", (w + 24, h + 28), (0, 0, 0, 0)); sh = Image.new("L", im.size, 0)
        ImageDraw.Draw(sh).rounded_rectangle([12, 18, 12 + w, 18 + h], h // 2, fill=140); im.putalpha(sh.filter(ImageFilter.GaussianBlur(6)))
        im = Image.composite(im, Image.new("RGBA", im.size, (0, 0, 0, 0)), im); d = ImageDraw.Draw(im)
        d.rounded_rectangle([12, 12, 12 + w, 12 + h], h // 2, fill=C["red"] + (255,))
        d.text((12 + px - bb[0], 12 + py - bb[1]), text, font=f, fill=C["label_text"] + (255,))
        LABC[key] = im
    return LABC[key]

def draw_callout(lay, img, c, t, cam):
    lt = t - c["t0"]; out = fx.clamp01((c["t1"] - t) / CO["fade_out"])
    X0, Y0, X1, Y1 = out_rect(c, cam); pad = CO["pad"]; X0 -= pad; Y0 -= pad; X1 += pad; Y1 += pad
    p = fx.clamp01(lt / CO["draw"]); sc = CO["scale_from"] - (CO["scale_from"] - 1) * fx.back_out(fx.clamp01(lt / (CO["draw"] * 1.3)), 1.4)
    mx, my = (X0 + X1) / 2, (Y0 + Y1) / 2; X0, X1 = mx + (X0 - mx) * sc, mx + (X1 - mx) * sc; Y0, Y1 = my + (Y0 - my) * sc, my + (Y1 - my) * sc
    if c["spot"] and CO["spot_dim"] > 0:   # dim the screen outside the callout
        a = CO["spot_dim"] * fx.clamp01(lt / CO["draw"]) * out
        if a > 0.01:
            reg = img[by:by + bh, bx:bx + bw].astype(np.float32); keep = np.zeros((bh, bw, 1), np.float32)
            ix0, iy0, ix1, iy1 = [int(round(v)) for v in (X0 - bx, Y0 - by, X1 - bx, Y1 - by)]
            keep[max(iy0, 0):max(iy1, 0), max(ix0, 0):max(ix1, 0)] = 1
            img[by:by + bh, bx:bx + bw] = (reg * (1 - a * (1 - keep) * BOX_M)).astype(np.uint8)
    pts = rr_points(X0, Y0, X1, Y1, CO["radius"] * sc); n = max(2, int(len(pts) * fx.ease_out(p)))
    tb = math.floor(t * CO["wobble_fps"]); A = CO["wobble_px"]
    pts = [(x + A * math.sin(i * 0.37 + tb * 2.1 + c["seed"]), y + A * math.cos(i * 0.29 + tb * 1.7 + c["seed"])) for i, (x, y) in enumerate(pts[:n])]
    d = ImageDraw.Draw(lay); al = int(255 * out); sw = CO["stroke"]
    d.line([(x + 3, y + 4) for x, y in pts], fill=C["shadow"] + (int(110 * out),), width=sw + 4, joint="curve")
    d.line(pts, fill=C["red"] + (al,), width=sw, joint="curve")
    for x, y in (pts[0], pts[-1]): d.ellipse([x - sw / 2, y - sw / 2, x + sw / 2, y + sw / 2], fill=C["red"] + (al,))
    if c["label"]:
        q = (lt - CO["draw"] * 0.7) / CO["label_pop"]
        if q > 0:
            im = label_img(c["label"], bw * CO["label_max_w"]); lw, lh = im.width - 24, im.height - 28
            ly = Y0 - CO["label_gap"] - lh / 2
            if ly - lh / 2 < by + 8: ly = Y1 + CO["label_gap"] + lh / 2          # no room above: put it below
            if ly + lh / 2 > by + bh - 8: ly = Y0 + CO["label_gap"] + lh / 2      # no room below either: inside the top
            lx = min(max(X0 + lw / 2, bx + 10 + lw / 2), bx + bw - 10 - lw / 2)
            fx.paste(lay, im, lx, ly + 2, max(0.05, fx.back_out(q, 2.0)), 0, fx.clamp01(q * 3) * out)
    return (X0, Y0, X1, Y1)

STC = {}
def step_img(e):
    if e["n"] not in STC:
        f, fn = F("ui", STP["size"]), F("ui", STP["num_size"]); h = STP["h"]; txt = e["text"]
        while txt and f.getlength(txt) + h + 60 > STP["max_w"]: txt = txt[:-1]
        if txt != e["text"]: txt = txt.rstrip() + "..."; print(f"note: step {e['n']} text was cut to fit: {txt}")
        w = int(h + (f.getlength(txt) + 34 if txt else 10) + 14)
        im = Image.new("RGBA", (w + 30, h + 34), (0, 0, 0, 0)); sh = Image.new("L", im.size, 0)
        ImageDraw.Draw(sh).rounded_rectangle([15, 22, 15 + w, 22 + h], h // 2, fill=120); im.putalpha(sh.filter(ImageFilter.GaussianBlur(7)))
        im = Image.composite(im, Image.new("RGBA", im.size, (0, 0, 0, 0)), im); d = ImageDraw.Draw(im)
        d.rounded_rectangle([15, 15, 15 + w, 15 + h], h // 2, fill=C["chip_bg"] + (255,))
        d.ellipse([15 + 7, 15 + 7, 15 + h - 7, 15 + h - 7], fill=C["red"] + (255,))
        s = str(e["n"]); bb = fn.getbbox(s); d.text((15 + h / 2 - (bb[0] + bb[2]) / 2, 15 + h / 2 - (bb[1] + bb[3]) / 2), s, font=fn, fill=(255, 255, 255, 255))
        if txt: bb = f.getbbox(txt); d.text((15 + h + 14, 15 + h / 2 - (bb[1] + bb[3]) / 2), txt, font=f, fill=C["chip_text"] + (255,))
        STC[e["n"]] = im
    return STC[e["n"]]

TAGIM = None
if scr.get("tag"):
    f = F("small", TAG["size"]); s = scr["tag"].strip(); bb = f.getbbox(s); w, h = int(bb[2] - bb[0] + 28), int(bb[3] - bb[1] + 16)
    TAGIM = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(TAGIM)
    d.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=C["tag_bg"] + (150,)); d.text((14 - bb[0], 8 - bb[1]), s, font=f, fill=C["tag_text"] + (255,))

# ---------------------------------------------------------------- captions
def cap_w(g, size):
    fc = F("cap", size); txt = [w["w"].strip(",.") for w in g]
    return sum(fc.getlength(s) for s in txt) + fc.getlength(" ") * (len(txt) - 1)
raw, cur = [], []
for w in words:
    cur.append(w)
    if len(cur) >= CA["max_words"] or w["w"].endswith((".", ",", "?", "!")): raw.append(cur); cur = []
if cur: raw.append(cur)
groups = []
def add_group(g):
    size = CA["size"]; wd = cap_w(g, size)
    if wd > CA["max_w"] * W: size = int(size * CA["max_w"] * W / wd)
    if size < CA["min_size"] and len(g) > 1: add_group(g[:len(g) // 2]); add_group(g[len(g) // 2:]); return
    groups.append({"w": g, "size": max(10, size)})
for g in raw: add_group(g)
STOP = set("a an the and or but so to of in on at for with as is are was were be been am i you he she it we they me my your our "
           "his her its their this that these those here there do did does have has had not no just than then from by up out over "
           "into about if when what who how all very really also".split())
def keys_of(g):
    k = [w for w in g if fx.norm(w["w"]) in accent]
    if k or accent: return k
    cand = [w for w in g if fx.norm(w["w"]) and fx.norm(w["w"]) not in STOP]
    num = [w for w in cand if any(ch.isdigit() for ch in w["w"])]
    return [num[0] if num else max(cand, key=lambda w: len(fx.norm(w["w"])))] if cand else []
def group_at(t):
    for k, g in enumerate(groups):
        nxt = groups[k + 1]["w"][0]["t0"] - 0.05 if k + 1 < len(groups) else 1e9
        if g["w"][0]["t0"] - 0.05 <= t <= min(g["w"][-1]["t1"] + 0.25, nxt): return g
CAPC = {}
def cap_img(s, key, size):
    if (s, key, size) not in CAPC:
        f = F("cap", size)
        if key:
            bb = f.getbbox(s); px, py = CA["key_pad"]; w, h = int(bb[2] - bb[0] + 2 * px), int(size * 1.02 + 2 * py)
            im = Image.new("RGBA", (w + 16, h + 16), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            d.rounded_rectangle([8, 10, 8 + w, 10 + h], CA["key_radius"], fill=(0, 0, 0, 110))
            d.rounded_rectangle([8, 8, 8 + w, 8 + h], CA["key_radius"], fill=C["cap_key_bg"] + (255,))
            asc = f.getbbox("Hg"); d.text((8 + px - bb[0], 8 + py + (size * 1.02 - (asc[3] + asc[1])) / 2), s, font=f, fill=C["cap_key"] + (255,))
            CAPC[(s, key, size)] = im
        else: CAPC[(s, key, size)] = fx.text_img(s, f, C["cap"], stroke=CA["stroke"], stroke_fill=C["shadow"], shadow=(0, 0, 0), glow_px=8)
    return CAPC[(s, key, size)]

# ---------------------------------------------------------------- bubble side (moves away from callouts)
def bubble_side(t):
    if not face: return None
    act = next((c for c in callouts if c["t0"] <= t < c["t1"]), None)
    if not act: return home
    X0, Y0, X1, Y1 = out_rect(act, act["cam"]); r = BU["d"] / 2 + 20
    hx, hy = POS[home]
    hit = X1 > hx - r and X0 < hx + r and Y1 > hy - r and Y0 < hy + r
    return other[home] if hit else home
SIDE_T = []   # (time, side) changes, so the move can be eased
if face:
    prev = bubble_side(0)
    for i in range(N):
        s = bubble_side(i / FPS)
        if s != prev: SIDE_T.append((i / FPS, prev, s)); prev = s
def bubble_pos(t):
    if not face: return None
    last = (POS[home], 0.0, POS[home])
    for (ts, a, b) in SIDE_T:
        if ts <= t: last = (POS[a], ts, POS[b])
    a, ts, b = last; p = fx.ease_io((t - ts) / BU["move"]) if ts > 0 else 1
    return (a[0] + (b[0] - a[0]) * p, a[1] + (b[1] - a[1]) * p)

# ---------------------------------------------------------------- frame
def frame_at(i, sframe, fframe):
    t = i / FPS; cam = cam_at(t); cx, cy, s = cam
    img = (FILL if IS_IMG else fill_from(sframe)).copy()
    M = np.float32([[s, 0, bw / 2 - cx * s], [0, s, bh / 2 - cy * s]])
    src = page if IS_IMG else sframe
    tile = cv2.warpAffine(src, M, (bw, bh), flags=cv2.INTER_LINEAR if s >= 0.8 else cv2.INTER_AREA, borderMode=cv2.BORDER_CONSTANT, borderValue=(20, 20, 24))
    pin = fx.ease_out(t / SC["enter"])
    img = (img.astype(np.float32) * (1 - SHADOW * 0.9 * pin)).astype(np.uint8)
    reg = img[by:by + bh, bx:bx + bw].astype(np.float32)
    img[by:by + bh, bx:bx + bw] = (tile * BOX_M * pin + reg * (1 - BOX_M * pin)).astype(np.uint8)
    lay = BORDER.copy()
    for c in callouts:
        if c["t0"] <= t < c["t1"]: draw_callout(lay, img, c, t, cam)
    # step chip
    e = next((e for e in steps if e["t"] <= t < e["t1"]), None)
    if e:
        im = step_img(e); lt = t - e["t"]; p = fx.back_out(fx.clamp01(lt / STP["pop"]), 1.6)
        outp = fx.clamp01((e["t1"] - t) / 0.18) if e["t1"] <= DUR else 1
        fx.paste(lay, im, STP["x"] - 15 + im.width / 2 - (1 - p) * STP["slide"], STP["y"] + STP["h"] / 2, 1, 0, fx.clamp01(lt / 0.12) * outp)
    if TAGIM:   # right end of the step-chip row; below the screen if a long chip would touch it
        chip_r = STP["x"] + (step_img(e).width - 30 if e else 0)
        if chip_r + 24 < W - STP["x"] - TAGIM.width: fx.paste(lay, TAGIM, W - STP["x"] - TAGIM.width / 2, STP["y"] + STP["h"] / 2, 1, 0, pin)
        else: fx.paste(lay, TAGIM, bx + TAGIM.width / 2 + 4, by + bh + TAG["gap"] + TAGIM.height / 2, 1, 0, pin)
    # face bubble
    if face and fframe is not None:
        x0, y0, sd = FBOX; crop = cv2.resize(fframe[y0:y0 + sd, x0:x0 + sd], (BU["d"], BU["d"]), interpolation=cv2.INTER_AREA)
        fim = Image.fromarray(crop[..., ::-1]).convert("RGBA"); fim.putalpha(CIRC)
        comp = RING.copy(); comp.alpha_composite(fim, (30, 30))
        lvl = env[min(i, len(env) - 1)] if env is not None else 0
        px_, py_ = bubble_pos(t); sc = fx.back_out(fx.clamp01((t - 0.15) / BU["enter"]), 1.8) * (1 + BU["pulse"] * lvl)
        fx.paste(lay, comp, px_, py_, max(sc, 0.03), 0, fx.clamp01((t - 0.15) / 0.15))
    g = group_at(t)
    if g:
        keys = keys_of(g["w"]); txt = [w["w"].strip(",.") for w in g["w"]]; fc = F("cap", g["size"]); sp = fc.getlength(" ") * 1.25
        tot = sum(fc.getlength(x) for x in txt) + sp * (len(txt) - 1); x = W / 2 - tot / 2
        for s_, w in zip(txt, g["w"]):
            a = fx.ease_out((t - w["t0"] + 0.05) / 0.12)
            if a > 0: fx.paste(lay, cap_img(s_, w in keys, g["size"]), x + fc.getlength(s_) / 2, CA["y"] + 10 * (1 - a), 1, 0, a)
            x += fc.getlength(s_) + sp
    bb = lay.getbbox()
    if not bb: return img
    x0, y0, x1, y1 = bb; img[y0:y1, x0:x1] = fx.composite(img[y0:y1, x0:x1], lay.crop(bb)); return img

print(f"screen {SW}x{SH} {'image (scroll)' if SCROLL else 'image' if IS_IMG else 'video'} in box {bx},{by} {bw}x{bh}; {len(callouts)} callouts, {len(steps)} steps, {DUR:.1f} s")
print("callouts:", [(round(c["t0"], 2), round(c["t1"], 2), c["label"], "zoom" if c["zoom"] else "") for c in callouts])
SS = None if IS_IMG else subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(float(scr.get("ss", 0))), "-i", spath, "-vf", f"fps={FPS},scale={SW}:{SH}",
                                            "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
last_s = [None]
def next_screen():
    if SS is None: return None
    b = SS.stdout.read(SW * SH * 3)
    if len(b) == SW * SH * 3: last_s[0] = np.frombuffer(b, np.uint8).reshape(SH, SW, 3)
    if last_s[0] is None: raise SystemExit("no frames from the screen recording " + spath)
    return last_s[0]

if PREVIEW:
    want = sorted({round(min(c["t0"] + 0.75, c["t1"] - 0.05), 2) for c in callouts} | {round(min(e["t"] + 0.45, DUR - 0.05), 2) for e in steps[:1]})
    if not want: want = [round(DUR / 2, 2)]
    if len(want) > 8: want = [want[int(k * (len(want) - 1) / 7)] for k in range(8)]
    WANT_I = {min(N - 1, int(round(x * FPS))) for x in want}; shots = []
    for i in range(N):
        sf = next_screen(); ff = FS.next() if FS else None
        if i in WANT_I: shots.append(frame_at(i, sf, ff))
        if i / FPS > want[-1] + 0.1: break
    fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 4, [f"{x:.1f}s" for x in want]); print("preview", len(shots), "frames"); sys.exit()

tmp = os.path.join(OUTD, "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for i in range(N): enc.write(frame_at(i, next_screen(), FS.next() if FS else None))
enc.close()
if FS: FS.close()
if SS: SS.kill()
mix = fx.Mix(DUR); has_audio = False
if voice: mix.add(fx.load_audio(voice), 0, -1); has_audio = True
if not IS_IMG and plan.get("screen_audio"):
    a = fx.load_audio(spath, float(scr.get("ss", 0)), DUR)
    if len(a) and np.abs(a).max() > 1e-4: mix.add(a, 0, -1 if not voice else -14); has_audio = True
if plan.get("music"): mix.music(P(plan["music"]["path"]), plan["music"]["start"], plan["music"].get("db", -22)); has_audio = True
SF, DB = {k: fx.load_audio(P(v)) for k, v in st["sfx"].items()}, st["sfx_db"]
def sfx(kind, t):
    name = st["sfx_for"].get(kind)
    if name and 0 <= t < DUR - 0.1: mix.add(SF[name], max(0, t - 0.02), DB[name])
for c in callouts:
    sfx("callout", c["t0"]); has_audio = True
    if c["label"]: sfx("label", c["t0"] + CO["draw"] * 0.7)
    if c["zoom"]: sfx("zoom", c["t0"] - CAM["move"] * 0.6)
for e in steps: sfx("step", e["t"])
if not has_audio: raise SystemExit("nothing to hear: give a voice, a song or callouts")
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); mix.mux(tmp, out, st["lufs"]); print("wrote", out)
