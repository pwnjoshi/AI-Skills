"""Split cam (9:16): talking head in the top half, a second camera / b-roll in the bottom half, a thin divider between them,
name/label tags, word-timed captions sitting ON the divider line (dark pill, key words yellow, karaoke fill), bottom clips cut
on spoken words (small flash + click), and optional swaps where one panel grows to full frame on chosen words, then shrinks back.

Usage: python splitcam.py PLAN.json [--preview]
PLAN: {"video": cut talking head, "voice": wav, "seconds": optional, "face": {"cx", "cy"}, "accent": [caption words],
       "top_label": "tag on the top panel" (optional),
       "bottom": [{"src": clip, "ss": start s, "at": "word#2" | "t": s, "label": "tag", "cy": 0-1 framing}],   # first one starts at 0
       "swaps": [{"at": "word" | "t": s, "dur": s, "panel": "bottom" | "top"}],
       "split": 0.5 (optional), "music": {"path", "start", "db"}, "out"}"""
import json, os, subprocess, sys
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
LA, TOP, BOT, TG, CA, SW_ = st["layout"], st["top"], st["bottom"], st["tags"], st["captions"], st["swap"]
for k in ("video", "voice"):
    if not os.path.exists(P(plan[k])): raise SystemExit(f"{k} not found: {P(plan[k])}")
voice = P(plan["voice"]); DUR = float(plan.get("seconds") or fx.duration(voice)); N = int(DUR * FPS)
words = [w for w in fx.transcribe(voice, os.path.join(OUTD, "words.json")) if w["t0"] < DUR]
order = [fx.norm(w["w"]) for w in words]; accent = {fx.norm(w) for w in plan.get("accent", [])}
split = float(plan.get("split") or LA["split"])
if not 0.3 <= split <= 0.7: raise SystemExit("split must be between 0.3 and 0.7")
DIV = int(H * split)                 # divider y at rest
face = plan.get("face", {}); fcy = face.get("cy", 0.42) * H

def when(e, what):
    if "t" in e and e["t"] not in (None, ""):
        t = float(e["t"])
        if not 0 <= t < DUR: raise SystemExit(f"{what} at {t:g} s is outside the {DUR:.1f} s video")
        return t
    if not e.get("at"): raise SystemExit(f'{what} needs "t" (seconds) or "at" (a spoken word)')
    word, _, nth = str(e["at"]).partition("#"); nth = int(nth or e.get("nth", 1)); n = fx.norm(word)
    hits = [k for k, x in enumerate(order) if x == n]
    if len(hits) < nth: raise SystemExit(f'"{e["at"]}" is said {len(hits)} time(s) in the first {DUR:.1f} s, not {nth}. Spoken: ' + " ".join(w["w"] for w in words[:80]))
    return words[hits[nth - 1]]["t0"]

# ---------------------------------------------------------------- bottom clips (cut on spoken words)
clips = []
for k, c in enumerate(plan.get("bottom", [])):
    p = P(c["src"])
    if not os.path.exists(p): raise SystemExit(f"bottom clip {k + 1} not found: {p}")
    t = 0.0 if (k == 0 and "at" not in c and "t" not in c) else when(c, f"bottom clip {k + 1}")
    clips.append({"src": p, "ss": float(c.get("ss") or 0), "t": t, "label": (c.get("label") or "").strip(), "cy": float(c.get("cy", 0.5)), "len": fx.duration(p)})
if not clips: raise SystemExit('add at least one bottom clip: "bottom": [{"src": ..., "ss": 0}]')
clips.sort(key=lambda c: c["t"])
if clips[0]["t"] > 0.01: print(f"note: the first bottom clip is timed at {clips[0]['t']:.2f} s; it starts at 0 instead (the bottom panel is never empty)"); clips[0]["t"] = 0.0
for k, c in enumerate(clips):
    c["t1"] = clips[k + 1]["t"] if k + 1 < len(clips) else DUR
    if c["t1"] - c["t"] < 0.4: print(f"warning: bottom clip {k + 1} is on screen only {c['t1'] - c['t']:.2f} s")
    if c["ss"] >= c["len"] - 0.2: raise SystemExit(f'bottom clip {k + 1}: start {c["ss"]:g} s is past the end of {os.path.basename(c["src"])} ({c["len"]:.1f} s)')
    if c["ss"] + (c["t1"] - c["t"]) > c["len"]: print(f"note: {os.path.basename(c['src'])} is shorter than its slot; its last frame holds")

# ---------------------------------------------------------------- swaps (a panel grows to full frame)
swaps = []
for k, e in enumerate(plan.get("swaps", [])):
    pn = e.get("panel", "bottom")
    if pn not in ("top", "bottom"): raise SystemExit(f'swap {k + 1}: panel must be "top" or "bottom"')
    t0 = when(e, f"swap {k + 1}"); swaps.append({"t0": t0, "t1": min(DUR, t0 + float(e.get("dur") or SW_["dur"])), "panel": pn})
swaps.sort(key=lambda s: s["t0"])
for a, b in zip(swaps, swaps[1:]):
    if b["t0"] < a["t1"] + 0.05: a["t1"] = b["t0"] - 0.05; print(f"note: swap at {a['t0']:.2f} s shortened so the next swap can start")
swaps = [s for s in swaps if s["t1"] - s["t0"] > SW_["grow"] * 0.8]

def swap_state(t):
    """-> (panel, amount 0..1)"""
    for s in swaps:
        if s["t0"] <= t < s["t1"] + SW_["shrink"]:
            if t < s["t1"]: return s["panel"], fx.ease_io((t - s["t0"]) / SW_["grow"])
            return s["panel"], 1 - fx.ease_io((t - s["t1"]) / SW_["shrink"])
    return None, 0.0

# ---------------------------------------------------------------- frame readers
TH = fx.Stream(P(plan["video"]), W, H, FPS)
class ClipReader:
    def __init__(self, c):
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f'{c["ss"]:.3f}', "-i", c["src"], "-an", "-vf",
                                   f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); self.last = None
    def next(self):
        b = self.p.stdout.read(W * H * 3)
        if len(b) == W * H * 3: self.last = np.frombuffer(b, np.uint8).reshape(H, W, 3)
        if self.last is None: raise SystemExit("no frames from a bottom clip")
        return self.last
    def close(self): self.p.kill()
cur_reader = [None, -1]
def bottom_frame(t):
    k = max(j for j, c in enumerate(clips) if c["t"] <= t + 1e-6)
    if cur_reader[1] != k:
        if cur_reader[0]: cur_reader[0].close()
        cur_reader[0], cur_reader[1] = ClipReader(clips[k]), k
    return cur_reader[0].next(), k

def window(full, h, cy, zoom=1.0):
    """W x h crop of a full 1080x1920 frame centred on cy (pixels), optional extra zoom"""
    h = max(2, int(h)); ww, hh = int(W / zoom), int(h / zoom)
    y0 = int(min(max(cy - hh / 2, 0), H - hh)); x0 = (W - ww) // 2
    crop = full[y0:y0 + hh, x0:x0 + ww]
    return crop if zoom == 1.0 else cv2.resize(crop, (W, h), interpolation=cv2.INTER_LINEAR)

# ---------------------------------------------------------------- tags + captions
TAGC = {}
def tag_img(text):
    if text not in TAGC:
        f = F("tag", TG["size"]); bb = f.getbbox(text); px, py = TG["pad"]; dot = TG["dot"]
        w, h = int(bb[2] - bb[0] + 2 * px + dot + 12), int(TG["size"] * 1.05 + 2 * py)
        im = Image.new("RGBA", (w + 20, h + 24), (0, 0, 0, 0)); sh = Image.new("L", im.size, 0)
        ImageDraw.Draw(sh).rounded_rectangle([10, 16, 10 + w, 16 + h], TG["radius"], fill=110); im.putalpha(sh.filter(ImageFilter.GaussianBlur(6)))
        d = ImageDraw.Draw(im); d.rounded_rectangle([10, 10, 10 + w, 10 + h], TG["radius"], fill=C["tag_bg"] + (TG["bg_alpha"],))
        d.ellipse([10 + px, 10 + h / 2 - dot / 2, 10 + px + dot, 10 + h / 2 + dot / 2], fill=C["tag_dot"] + (255,))
        asc = f.getbbox("Hg"); d.text((10 + px + dot + 12 - bb[0], 10 + py + (TG["size"] * 1.05 - (asc[1] + asc[3])) / 2), text, font=f, fill=C["tag_text"] + (255,))
        TAGC[text] = im
    return TAGC[text]

def cap_txt(w): return w["w"].strip(",.")
def g_width(g, size):
    f, fk = F("cap", size), F("cap", int(size * CA["key_scale"]))
    return sum((fk if fx.norm(w["w"]) in accent else f).getlength(cap_txt(w)) for w in g) + f.getlength(" ") * (len(g) - 1)
raw, cur = [], []
for w in words:
    cur.append(w)
    if len(cur) >= CA["max_words"] or w["w"].endswith((".", ",", "?", "!")): raw.append(cur); cur = []
if cur: raw.append(cur)
groups = []
def add_group(g):
    size = CA["size"]; wd = g_width(g, size); room = CA["max_w"] * W - 2 * CA["pad"][0]
    if wd > room: size = int(size * room / wd)
    if size < CA["min_size"] and len(g) > 1: add_group(g[:len(g) // 2]); add_group(g[len(g) // 2:]); return
    groups.append({"w": g, "size": max(12, size)})
for g in raw: add_group(g)
def group_at(t):
    for k, g in enumerate(groups):
        nxt = groups[k + 1]["w"][0]["t0"] - 0.05 if k + 1 < len(groups) else 1e9
        if g["w"][0]["t0"] - 0.05 <= t <= min(g["w"][-1]["t1"] + 0.3, nxt): return g

def draw_caption(lay, g, t, cy):
    size = g["size"]; f, fk = F("cap", size), F("cap", int(size * CA["key_scale"])); sp = f.getlength(" ")
    tw = g_width(g["w"], size); px, py = CA["pad"]; bh = int(size * 1.25 + 2 * py); bw = int(tw + 2 * px)
    a = fx.ease_out((t - g["w"][0]["t0"] + 0.06) / 0.14); x0 = W / 2 - bw / 2; y0 = cy - bh / 2 + (1 - a) * 8
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle([x0, y0 + 5, x0 + bw, y0 + bh + 5], CA["radius"], fill=(0, 0, 0, int(90 * a)))
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], CA["radius"], fill=C["cap_bg"] + (int(CA["bg_alpha"] * a),))
    x = x0 + px; asc = f.getbbox("Hg"); base = y0 + bh / 2 - (asc[1] + asc[3]) / 2
    for w in g["w"]:
        key = fx.norm(w["w"]) in accent; ff = fk if key else f; s = cap_txt(w)
        said = fx.clamp01((t - w["t0"] + 0.04) / 0.1); al = int(255 * a * (0.42 + 0.58 * said))
        ka = ff.getbbox("Hg"); yb = y0 + bh / 2 - (ka[1] + ka[3]) / 2
        d.text((x, yb if key else base), s, font=ff, fill=(C["cap_key"] if key else C["cap"]) + (al,))
        x += ff.getlength(s) + sp

# ---------------------------------------------------------------- frame
def frame_at(i, th, bt, k):
    t = i / FPS; panel, amt = swap_state(t); c = clips[k]
    div = DIV
    if panel == "bottom": div = DIV * (1 - amt)
    elif panel == "top": div = DIV + (H - DIV) * amt
    div = int(round(div)); img = np.empty((H, W, 3), np.uint8)
    if div > 0:   # top panel: talking head framed on the face; recentres as it grows on a top swap
        tz = TOP["zoom"]; cy = fcy
        if panel == "top": cy = fcy + (H / 2 - fcy) * amt; tz = 1 + (tz - 1) * (1 - amt)
        img[:div] = window(th, div, cy, tz)
    if div < H:
        lt = (t - c["t"]) / max(c["t1"] - c["t"], 0.5); z = 1 + BOT["push"] * lt
        cy = c["cy"] * H
        if panel == "bottom": cy = cy + (H / 2 - cy) * amt
        img[div:] = window(bt, H - div, cy, z * BOT["zoom"])
        fl = BOT["cut_flash_alpha"] * fx.clamp01(1 - (t - c["t"]) / BOT["cut_flash"]) if k > 0 else 0
        if fl > 0.01: img[div:] = (img[div:] + (255 - img[div:].astype(np.float32)) * fl).astype(np.uint8)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    vis = 1 - amt   # divider + panel tags fade while a panel is full frame
    if 0 < div < H and vis > 0.02:
        g = Image.new("RGBA", (W, LA["divider_glow"] * 4 + LA["divider"]), (0, 0, 0, 0))
        ImageDraw.Draw(g).rectangle([0, LA["divider_glow"] * 2, W, LA["divider_glow"] * 2 + LA["divider"]], fill=(0, 0, 0, int(160 * vis)))
        g = g.filter(ImageFilter.GaussianBlur(LA["divider_glow"] / 2)); lay.alpha_composite(g, (0, div - LA["divider_glow"] * 2 - LA["divider"] // 2))
        d.rectangle([0, div - LA["divider"] // 2, W, div + (LA["divider"] + 1) // 2], fill=C["divider"] + (int(LA["divider_alpha"] * vis),))
    if plan.get("top_label") and vis > 0.02 and div > TG["top_y"] + 80:
        im = tag_img(plan["top_label"]); p = fx.back_out(fx.clamp01((t - 0.2) / TG["pop"]), 1.6)
        fx.paste(lay, im, TG["margin"] + im.width / 2 - 10, TG["top_y"] + im.height / 2, max(p, 0.05), 0, fx.clamp01((t - 0.2) / 0.1) * vis)
    tv = fx.clamp01(1 - amt * 3)   # bottom tag leaves early so the moving caption never runs over it
    if c["label"] and tv > 0.02:
        im = tag_img(c["label"]); lt = t - c["t"]; p = fx.back_out(fx.clamp01((lt - 0.05) / TG["pop"]), 1.6)
        fx.paste(lay, im, TG["margin"] + im.width / 2 - 10, div + TG["bottom_inset"] + 50 + im.height / 2, max(p, 0.05), 0, fx.clamp01((lt - 0.05) / 0.1) * tv)
    g = group_at(t)
    if g:
        cy = DIV + (SW_["cap_y"] - DIV) * amt if panel else DIV
        draw_caption(lay, g, t, cy)
    bb = lay.getbbox()
    if not bb: return img
    x0, y0, x1, y1 = bb; img[y0:y1, x0:x1] = fx.composite(img[y0:y1, x0:x1], lay.crop(bb)); return img

print(f"{DUR:.1f} s, divider at {DIV}px; bottom clips:", [(os.path.basename(c["src"]), round(c["t"], 2), c["label"]) for c in clips],
      "swaps:", [(round(s["t0"], 2), round(s["t1"], 2), s["panel"]) for s in swaps])
if PREVIEW:
    want = {round(c["t"] + 0.5, 2) for c in clips} | {round(s["t0"] + SW_["grow"] + 0.15, 2) for s in swaps} | {round(min(DUR - 0.1, 1.0), 2)}
    want = sorted(x for x in want if x < DUR)
    if len(want) > 8: want = [want[int(k * (len(want) - 1) / 7)] for k in range(8)]
    WI = {min(N - 1, int(round(x * FPS))) for x in want}; shots = []
    for i in range(N):
        th = TH.next(); bt, k = bottom_frame(i / FPS)
        if i in WI: shots.append(frame_at(i, th, bt, k))
        if i > max(WI): break
    fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 4, [f"{x:.1f}s" for x in want]); print("preview", len(shots), "frames"); sys.exit()
tmp = os.path.join(OUTD, "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for i in range(N):
    th = TH.next(); bt, k = bottom_frame(i / FPS); enc.write(frame_at(i, th, bt, k))
enc.close(); TH.close()
if cur_reader[0]: cur_reader[0].close()
mix = fx.Mix(DUR); mix.add(fx.load_audio(voice), 0, -1)
if plan.get("music"): mix.music(P(plan["music"]["path"]), plan["music"]["start"], plan["music"].get("db", -22))
SF, DB = {k: fx.load_audio(P(v)) for k, v in st["sfx"].items()}, st["sfx_db"]
def sfx(kind, t):
    name = st["sfx_for"].get(kind)
    if name and 0 <= t < DUR - 0.1: mix.add(SF[name], max(0, t - 0.03), DB[name])
for c in clips[1:]: sfx("cut", c["t"])
for s in swaps: sfx("swap", s["t0"])
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); mix.mux(tmp, out, st["lufs"]); print("wrote", out)
