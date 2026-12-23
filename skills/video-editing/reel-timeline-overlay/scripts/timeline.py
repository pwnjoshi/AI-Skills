"""Editing-timeline overlay renderer (9:16).
Lower ~60%: the footage (one or more clips, cover-cropped, gentle push). Top ~40%: a drawn non-linear-editor panel with a
time ruler, a playhead synced to real time, track headers (V1, A1, A2 ...) and coloured clip blocks. Each SFX block pops onto
its track at the moment that sound is mixed in, and its waveform is drawn from that SFX file's real audio (truthful overlay).
Usage: python scripts/timeline.py PLAN.json [--preview]   (renders go to out/ beside the plan, or $REEL_OUT)"""
import json, os, sys, re, difflib, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

plan = json.load(open(sys.argv[1], encoding="utf-8")); PREVIEW = "--preview" in sys.argv
OUTD = os.path.dirname(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); os.makedirs(OUTD, exist_ok=True)
st = json.load(open(os.path.join(HERE, plan.get("style", "style.json")), encoding="utf-8"))
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"])
L, TX, MO, GR, CH = st["layout"], st["text"], st["motion"], st["grade"], st["chrome"]
TH = {k: (tuple(v) if k != "sfx" else [tuple(c) for c in v]) for k, v in st["themes"][plan.get("theme", "teal")].items()}
P = fx.resolver(sys.argv[1])
DUR = float(plan["seconds"]); N = int(round(DUR * FPS))
FY = L["footage_y"]; FH = H - FY
PPS = L["px_per_s"]

# ------------------------------------------------------------------ clips (V1)
clips = [dict(c) for c in plan["clips"]]
if not clips: raise SystemExit("need at least one clip")
fixed = sum(float(c["dur"]) for c in clips if c.get("dur")); free = [c for c in clips if not c.get("dur")]
for c in free: c["dur"] = max(0.5, (DUR - fixed) / len(free))
t = 0.0
for c in clips: c["t0"] = t; t += float(c["dur"]); c["t1"] = t
clips[-1]["t1"] = DUR; clips = [c for c in clips if c["t0"] < DUR - 0.05]

# ------------------------------------------------------------------ audio layers
music = plan.get("music")
if music: music["path"] = P(music["path"])
SFX_DIR = P(plan["sfx_dir"]) if plan.get("sfx_dir") else os.path.join(HERE, "assets", "sfx")   # default: the skill's own sound effects
AUD_EXT = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg")
SFX_FILES = sorted(f for f in os.listdir(SFX_DIR) if f.lower().endswith(AUD_EXT) and "cookie" not in f.lower()) if os.path.isdir(SFX_DIR) else []
key = lambda s: re.sub(r"[^a-z0-9]", "", os.path.splitext(s.lower())[0] if s.lower().endswith(AUD_EXT) else s.lower())
def find_sfx(name):
    if os.path.isabs(name) and os.path.exists(name): return name
    ks = {key(f): f for f in SFX_FILES}; k = key(name)
    hit = ks.get(k) or next((f for kk, f in ks.items() if k and (k in kk or kk in k)), None)
    if not hit:
        m = difflib.get_close_matches(k, list(ks), 1, 0.6); hit = ks[m[0]] if m else None
    if not hit: raise SystemExit(f'no sound effect matching "{name}" in {SFX_DIR}. Available: ' + ", ".join(SFX_FILES))
    return os.path.join(SFX_DIR, hit)

def beat_grid():
    if music:
        try:
            b = fx.beats(music["path"], music.get("start", 0), DUR + 1)
            if len(b) > 3: return b
        except Exception as e: print("beat detection failed:", e)
    return list(np.arange(st["grid_start_s"], DUR, 1.0))

raw = plan.get("layers") or []
if raw == "auto":   # one layer per gap on the beat grid, cycling through the short SFX files
    short = [f for f in SFX_FILES if fx.duration(os.path.join(SFX_DIR, f)) <= st["auto_short_s"]] or SFX_FILES
    raw = [{"t": "auto", "sfx": f} for f in short] * 3
layers, grid, prev = [], None, None
for ly in raw:
    ly = dict(ly); tt = ly.get("t", "auto")
    if str(tt).strip().lower() == "auto":
        grid = grid or beat_grid(); lo = (prev + st["auto_gap_s"]) if prev is not None else st["auto_first_s"]
        nxt = [b for b in grid if b >= lo]
        if not nxt: continue
        tt = nxt[0]
    tt = float(tt)
    if tt >= DUR - 0.25: continue
    ly["t"] = tt; prev = tt
    if ly.get("sfx"):
        ly["path"] = find_sfx(ly["sfx"]); ly["audio"] = fx.load_audio(ly["path"])
        ly["dur"] = float(ly.get("dur") or len(ly["audio"]) / fx.SR)
        stem = os.path.splitext(os.path.basename(ly["path"]))[0]   # display-name map only when no label is given
        ly["label"] = (ly.get("label") or "").strip() or st.get("display_names", {}).get(stem.lower(), stem)
    else:
        ly["dur"] = float(ly.get("dur") or CH["marker_s"]); ly["label"] = (ly.get("label") or "").strip() or "marker"
    layers.append(ly)
layers.sort(key=lambda x: x["t"])
print("layers", [(round(x["t"], 2), x["label"]) for x in layers])

# ------------------------------------------------------------------ track layout
n_sfx_rows = max(1, min(len(layers), L["max_tracks"] - 2))
if plan.get("stack", "cascade") == "pack":   # reuse a row once the previous block on it has ended
    ends = []
    for ly in layers:
        r = next((i for i, e in enumerate(ends) if e <= ly["t"] - 0.05), None)
        if r is None: r = len(ends) if len(ends) < n_sfx_rows else int(np.argmin(ends)); ends += [0] * (r + 1 - len(ends))
        ends[r] = ly["t"] + ly["dur"]; ly["row"] = r
    n_sfx_rows = max(1, len(ends))
else:   # cascade: each new layer lands one row lower, wrapping (the stacked look); a row still playing is skipped
    ends, r = [0.0] * n_sfx_rows, -1
    for ly in layers:
        cand = [(r + 1 + k) % n_sfx_rows for k in range(n_sfx_rows)]
        r = next((q for q in cand if ends[q] <= ly["t"] - 0.05), None)
        if r is None: r = min(cand, key=lambda q: ends[q])   # every row busy: the one that ends soonest
        ends[r] = ly["t"] + ly["dur"]; ly["row"] = r
for i, ly in enumerate(layers): ly["color"] = TH["sfx"][i % len(TH["sfx"])]
NT = max(L["min_tracks"], 2 + n_sfx_rows)
PX, PY, PW, PH = L["panel_x"], L["panel_y"], L["panel_w"], L["panel_h"]
AX = PX + L["track_head_w"]; AY = PY + L["header_h"]; AW = PX + PW - 14 - AX; AH = PY + PH - 14 - AY
RH = int(min(L["track_h_max"], max(L["track_h_min"], (AH - L["ruler_h"]) / NT - L["track_gap"])))
def row_y(r): return L["ruler_h"] + r * (RH + L["track_gap"]) + L["track_gap"] // 2   # inside the area
names = ["V1", "A1"] + [f"A{k + 2}" for k in range(NT - 2)]
row_color = [TH["video"], TH["music"]] + [next((ly["color"] for ly in layers if ly["row"] == k), TH["dim"]) for k in range(NT - 2)]

def mix(a, b, k): return tuple(int(x * (1 - k) + y * k) for x, y in zip(a, b))
def fit_text(text, kind, size, maxw):
    f = F(kind, size)
    if f.getlength(text) <= maxw: return text, f
    while len(text) > 1 and f.getlength(text + "...") > maxw: text = text[:-1]
    return (text.rstrip() + "..." if len(text) > 1 else ""), f

def envelope(audio, n):
    m = np.abs(audio.mean(1)) if audio.ndim == 2 else np.abs(audio)
    if len(m) < n: m = np.pad(m, (0, n - len(m)))
    e = np.array([c.max() for c in np.array_split(m, n)]); e = e / (e.max() + 1e-9)
    return np.sqrt(e)

def block_img(w, h, color, label, env=None, thumb=None, flat=False):
    w = max(int(w), 24); im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im); r = 10
    d.rounded_rectangle((0, 0, w - 1, h - 1), r, fill=color + (255,), outline=mix(color, (255, 255, 255), 0.45) + (255,), width=2)
    lab_h = int(TX["block_size"] * 1.35); body = (5, lab_h, w - 5, h - 6)
    if thumb is not None:   # V1: thumbnail strip of the clip
        th = body[3] - body[1]; tw = int(thumb.width * th / thumb.height); t_im = thumb.resize((tw, th))
        strip = Image.new("RGBA", (body[2] - body[0], th)); x = 0
        while x < strip.width: strip.paste(t_im, (x, 0)); x += tw + 3
        m = Image.new("L", strip.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, strip.width - 1, th - 1), 6, fill=255)
        im.paste(strip, body[:2], m)
    elif env is not None:   # waveform from the real audio
        dark = mix(color, (0, 0, 0), 0.55); cy = (body[1] + body[3]) / 2; amp = (body[3] - body[1]) / 2 - 1
        xs = range(body[0] + 2, body[2] - 2, 4); e = np.interp(np.linspace(0, 1, len(xs)), np.linspace(0, 1, len(env)), env)
        for x, v in zip(xs, e):
            a = max(1.0, v * amp); d.rectangle((x, cy - a, x + 2, cy + a), fill=dark + (255,))
    elif flat:
        dark = mix(color, (0, 0, 0), 0.5); cy = (body[1] + body[3]) // 2
        for x in range(body[0] + 2, body[2] - 8, 14): d.line((x, cy, x + 7, cy), fill=dark + (255,), width=3)
    return im, label_img(label, color, w - 18)

def label_img(label, color, maxw):
    """Block name as its own small image so it can stay readable (sticky) while the block scrolls off the left edge."""
    txt, f = fit_text(label, "ui", TX["block_size"], maxw)
    if not txt: return None
    ink = (16, 18, 22) if sum(color) > CH["label_ink_threshold"] else (250, 250, 250); lab_h = int(TX["block_size"] * 1.35)
    im = Image.new("RGBA", (int(f.getlength(txt)) + 12, lab_h), color + (255,))
    ImageDraw.Draw(im).text((4, lab_h / 2 + 1), txt, font=f, fill=ink + (255,), anchor="lm"); return im

def put_block(a, im, lab, x, y):
    c0, c1 = max(0, -x), min(im.width, a.width - x)
    if c1 <= c0: return
    part = im.crop((c0, 0, c1, im.height)) if (c0 or c1 < im.width) else im
    a.paste(part, (x + c0, y), part)
    if lab is not None:
        lx = min(max(x, 0) + 6, x + im.width - lab.width - 6)
        if lx >= x + 4: a.paste(lab, (lx, y + 3))

# V1 / A1 blocks (present from the start: they are the edit itself)
CLIP_LEN = {}
def clip_len(c):
    if c["src"] not in CLIP_LEN: CLIP_LEN[c["src"]] = fx.duration(P(c["src"]))
    return CLIP_LEN[c["src"]]
def frame_at(c, lt):   # a clip shorter than its slot holds its last frame (same as the full render)
    seek = max(0.0, min(c.get("ss", 0) + lt, clip_len(c) - 0.1))
    vf = f"scale={W}:{FH}:force_original_aspect_ratio=increase,crop={W}:{FH}:(iw-{W})*{c.get('cx', 0.5)}:(ih-{FH})/2"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{seek:.3f}", "-i", P(c["src"]), "-frames:v", "1", "-vf", vf,
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    if len(raw) < W * FH * 3: raise SystemExit("cannot read a frame from " + c["src"])
    return np.frombuffer(raw, np.uint8)[:W * FH * 3].reshape(FH, W, 3)
blocks = []   # (row, t0, body image, label image)
for i, c in enumerate(clips):
    th = Image.fromarray(cv2.cvtColor(cv2.resize(frame_at(c, 0.3), (W // 6, FH // 6)), cv2.COLOR_BGR2RGB)).convert("RGBA")
    lab = c.get("label") or os.path.splitext(os.path.basename(c["src"]))[0]
    blocks.append((0, c["t0"], *block_img((c["t1"] - c["t0"]) * PPS - 3, RH, TH["video"], lab, thumb=th)))
if music:
    ma = fx.load_audio(music["path"], music.get("start", 0), DUR)
    mlab = music.get("label") or re.sub(r"_MP3$", "", os.path.splitext(os.path.basename(music["path"]))[0])
    blocks.append((1, 0.0, *block_img(DUR * PPS, RH, TH["music"], mlab, env=envelope(ma, int(DUR * PPS / 4)))))
for ly in layers:
    w = max(ly["dur"] * PPS, CH["min_block_w"])
    ly["img"], ly["lab"] = block_img(w, RH, ly["color"], ly["label"], env=envelope(ly["audio"], int(w / 4)) if "audio" in ly else None, flat="audio" not in ly)

# ------------------------------------------------------------------ static panel parts
def tc(t):
    f = int(round(t * FPS)); return f"{f // (FPS * 3600):02d}:{f // (FPS * 60) % 60:02d}:{f // FPS % 60:02d}:{f % FPS:02d}"
base = Image.new("RGBA", (W, FY), (0, 0, 0, 0))
sh = Image.new("RGBA", (W, FY), (0, 0, 0, 0))
ImageDraw.Draw(sh).rounded_rectangle((PX, PY + 10, PX + PW, PY + PH + 14), L["radius"], fill=(0, 0, 0, int(255 * L["panel_shadow"])))
base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
d = ImageDraw.Draw(base)
d.rounded_rectangle((PX, PY, PX + PW, PY + PH), L["radius"], fill=TH["panel"] + (246,), outline=TH["border"] + (255,), width=L["border"])
d.rounded_rectangle((PX + 2, PY + 2, PX + PW - 2, PY + L["header_h"]), L["radius"] - 2, fill=TH["header"] + (255,))
d.rectangle((PX + 2, PY + L["header_h"] - 12, PX + PW - 2, PY + L["header_h"]), fill=TH["header"] + (255,))
d.line((PX + 2, PY + L["header_h"], PX + PW - 2, PY + L["header_h"]), fill=TH["border"] + (255,), width=1)
hy = PY + L["header_h"] / 2
FR = F("mono", TX["ruler_size"]); FT = F("mono", TX["timecode_size"])
dr, dx, dg = CH["dot_r"], CH["dot_x"], CH["dot_gap"]
for k, c in enumerate(CH["dots"]): d.ellipse((PX + dx + k * dg - dr, hy - dr, PX + dx + k * dg + dr, hy + dr), fill=tuple(c) + (255,))
# title + fps tag must stay clear of the timecode on the right
tc_w = FT.getlength("00:00:00:00"); FS = F("ui", TX["header_size"] + CH["fps_size_delta"]); fps_txt = f"{FPS} fps"; fps_w = FS.getlength(fps_txt) + CH["title_gap"]
room = PW - CH["title_x"] - tc_w - CH["title_right_pad"]
seq, FH_ = fit_text((plan.get("sequence") or TX["sequence"]).strip() or TX["sequence"], "ui", TX["header_size"], room - fps_w)
if FH_.getlength(seq) + fps_w > room or seq.endswith("..."):   # no room for the fps tag: give the title the full width
    seq, FH_ = fit_text((plan.get("sequence") or TX["sequence"]).strip() or TX["sequence"], "ui", TX["header_size"], room); fps_txt = None
d.text((PX + CH["title_x"], hy), seq, font=FH_, fill=TH["text"] + (255,), anchor="lm")
if fps_txt: d.text((PX + CH["title_x"] + FH_.getlength(seq) + CH["title_gap"], hy + 2), fps_txt, font=FS, fill=TH["dim"] + (255,), anchor="lm")
BD = CH["badge"]
for r in range(NT):   # track headers
    y = AY + row_y(r); d.rounded_rectangle((PX + 10, y, AX - 8, y + RH), 9, fill=TH["head"] + (255,))
    d.text((PX + CH["track_name_x"], y + RH / 2), names[r], font=F("ui_bold", TX["track_size"]), fill=TH["text"] + (255,), anchor="lm")
    bx1 = AX - BD["right"]; bx0 = bx1 - BD["w"]; by0 = y + BD["top"]
    d.rounded_rectangle((bx0, by0, bx1, by0 + BD["h"]), BD["radius"], outline=TH["dim"] + (255,), width=2)
    d.text(((bx0 + bx1) / 2, by0 + BD["h"] / 2), "M" if r else "V", font=F("ui", BD["font"]), fill=TH["dim"] + (255,), anchor="mm")
lane_base = Image.new("RGB", (AW, AH), TH["panel"]); ld = ImageDraw.Draw(lane_base)
ld.rectangle((0, 0, AW, L["ruler_h"] - 2), fill=TH["header"])
for r in range(NT): ld.rectangle((0, row_y(r), AW, row_y(r) + RH), fill=TH["lane"] if r % 2 == 0 else TH["lane_alt"])
amask = Image.new("L", (AW, AH), 0); ImageDraw.Draw(amask).rounded_rectangle((0, 0, AW - 1, AH - 1), 12, fill=255)

def panel(t):
    """RGBA layer (W x FY) of the editor panel at time t."""
    lead = L["playhead_at"] * AW; vs = max(0.0, t * PPS - lead) / PPS
    X = lambda tt: int(round((tt - vs) * PPS))
    a = lane_base.copy(); ad = ImageDraw.Draw(a)
    s0 = int(np.floor(vs * 4)); s1 = int(np.ceil((vs + AW / PPS) * 4))
    for q in range(max(s0, 0), s1 + 1):   # ruler ticks every 0.25 s, labels every second
        x = X(q / 4); big = q % 4 == 0; tick = CH["ticks"][0] if big else (CH["ticks"][1] if q % 2 == 0 else CH["ticks"][2])
        ad.line((x, L["ruler_h"] - 2 - tick, x, L["ruler_h"] - 2), fill=TH["dim"], width=2 if big else 1)
        if big: ad.text((x + 6, 6), f"{q // 4 // 60:02d}:{q // 4 % 60:02d}", font=FR, fill=TH["dim"])
    active_rows = set()
    for r, t0, im, lab in blocks:
        x = X(t0)
        if x > AW or x + im.width < 0: continue
        put_block(a, im, lab, x, row_y(r))
        if t0 <= t < t0 + im.width / PPS: active_rows.add(r)
    for ly in layers:
        lt = t - ly["t"]
        if lt < 0: continue
        im = ly["img"]; x = X(ly["t"]); y = row_y(2 + ly["row"])
        if x > AW or x + im.width < 0: continue
        p = fx.clamp01(lt / MO["pop_s"])
        bx, by, bw, bh = x, y, im.width, im.height
        if p < 1:   # pop: grow from the block's left edge with a small overshoot
            s = MO["pop_from"] + (1 - MO["pop_from"]) * fx.back_out(p)
            bw, bh = max(1, int(im.width * s)), max(1, int(im.height * s)); by = int(y + (im.height - bh) / 2)
            full = im.copy()
            if ly["lab"] is not None: full.alpha_composite(ly["lab"], (6, 3))
            sim = full.resize((bw, bh), Image.BICUBIC); a.paste(sim, (bx, by), sim)
        else: put_block(a, im, ly["lab"], x, y)
        active = lt < ly["dur"]
        if active: active_rows.add(2 + ly["row"])
        fl = 1 - fx.clamp01(lt / MO["flash_s"])
        if fl > 0.02 or active:
            k = max(fl, MO["active_glow"] if active else 0)
            ad.rounded_rectangle((bx - 2, by - 2, bx + bw + 1, by + bh + 1), 11, outline=mix(ly["color"], (255, 255, 255), 0.4 + 0.6 * k), width=3 if fl > 0.02 else 2)
    px = X(t); pc = tuple(st["playhead"])   # playhead
    ad.line((px, L["ruler_h"] - 18, px, AH), fill=pc, width=4); ad.line((px, L["ruler_h"] - 18, px, AH), fill=(255, 255, 255), width=1)
    ad.polygon([(px - 11, 0), (px + 11, 0), (px + 11, 14), (px, 26), (px - 11, 14)], fill=pc)
    lay = base.copy(); lay.paste(a, (AX, AY), amask); dd = ImageDraw.Draw(lay)
    for r in active_rows:   # light up the header of a playing track
        y = AY + row_y(r); dd.rounded_rectangle((PX + 14, y + 10, PX + 20, y + RH - 10), 3, fill=row_color[r] + (255,))
    dd.text((PX + PW - 24, PY + L["header_h"] / 2), tc(t), font=FT, fill=TH["accent"] + (255,), anchor="rm")
    return lay

# ------------------------------------------------------------------ frame compose
LUT = np.clip((np.arange(256, dtype=np.float32) - 128) * GR["contrast"] + 128 + GR["lift"], 0, 255).astype(np.uint8)
def grade(f):   # contrast/lift via LUT, saturation by blending with grey (cv2 ops: fast and multithreaded)
    x = cv2.LUT(f, LUT)
    if abs(GR["sat"] - 1) < 1e-3: return x
    g = cv2.cvtColor(cv2.cvtColor(x, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    return cv2.addWeighted(x, GR["sat"], g, 1 - GR["sat"], 0)
BG = np.full((FY // 8, W // 8, 3), TH["bg"][::-1], np.uint8)
def over(dst, layer):
    """alpha-composite an RGBA PIL layer onto a BGR array of the same size"""
    a = np.asarray(layer); w = a[..., 3].astype(np.float32) * (1 / 255)
    return cv2.blendLinear(np.ascontiguousarray(a[..., 2::-1]), dst, w, 1 - w)
def compose(foot, c, lt, t):
    z = 1 + MO["push"] * lt / max(c["t1"] - c["t0"], 0.5)
    g = grade(fx.zoom(foot, z)); img = np.empty((H, W, 3), np.uint8); img[FY:] = g
    small = cv2.GaussianBlur(cv2.resize(g[:FH // 2], (W // 8, FY // 8), interpolation=cv2.INTER_AREA), (0, 0), GR["top_blur"] / 8)
    small = cv2.addWeighted(small, GR["top_dim"], BG, 1 - GR["top_dim"], 0)
    img[:FY] = over(cv2.resize(small, (W, FY), interpolation=cv2.INTER_LINEAR), panel(t))
    img[FY - 2:FY] = TH["border"][::-1]
    fo = fx.clamp01((t - (DUR - MO["fade_out_s"])) / MO["fade_out_s"])
    return cv2.convertScaleAbs(img, alpha=1 - fo) if fo > 0 else img

def clip_at(t): return next((c for c in clips if c["t0"] <= t < c["t1"]), clips[-1])

if PREVIEW:
    pick = [layers[int(i)] for i in np.unique(np.linspace(0, len(layers) - 1, min(len(layers), 6)).round())] if layers else []
    ts = sorted({0.4} | {round(ly["t"] + 0.12, 2) for ly in pick} | {round(DUR - 0.6, 2)})
    if len(ts) > 8: ts = ts[:7] + [ts[-1]]
    shots = []
    for t in ts:
        c = clip_at(t); lt = t - c["t0"]; shots.append(compose(frame_at(c, lt), c, lt, t))
    fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), plan.get("preview_scale", 4), [f"{t:.1f}s" for t in ts]); print("preview written"); sys.exit()

def reader(c, n):
    vf = f"fps={FPS},scale={W}:{FH}:force_original_aspect_ratio=increase,crop={W}:{FH}:(iw-{W})*{c.get('cx', 0.5)}:(ih-{FH})/2"
    ss = max(0.0, min(c.get("ss", 0), clip_len(c) - 0.1))
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{ss:.3f}", "-i", P(c["src"]), "-t", f"{n / FPS + 0.5:.3f}", "-vf", vf, "-an",
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    last = None; sz = W * FH * 3
    for _ in range(n):
        b = p.stdout.read(sz)
        if len(b) == sz: last = np.frombuffer(b, np.uint8).reshape(FH, W, 3)
        if last is None: raise SystemExit("no frames from " + c["src"])
        yield last
    p.kill()

tmp = os.path.join(OUTD, "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS); fi = 0
for c in clips:
    a, b = int(round(c["t0"] * FPS)), min(N, int(round(c["t1"] * FPS)))
    for k, foot in enumerate(reader(c, b - a)):
        t = (a + k) / FPS; enc.write(compose(foot, c, k / FPS, t)); fi += 1
    print(f"clip {os.path.basename(c['src'])} {b - a}f")
enc.close()

mx = fx.Mix(DUR)
if music: mx.music(music["path"], music.get("start", 0), music.get("db", st["music_db"]), 0.05, 1.0)
for ly in layers:
    if "audio" in ly: mx.add(ly["audio"], ly["t"], ly.get("db", st["sfx_db"]))
def soft_limit(y, plr):
    """gentle tanh limiter so peaks sit at most `plr` dB above the mix RMS (keeps the -14 LUFS master under -1 dBFS)"""
    rms = np.sqrt((y ** 2).mean()) + 1e-9; c = rms * 10 ** (plr / 20); t = c * 0.6; a = np.abs(y); k = a > t
    y[k] = np.sign(y[k]) * (t + (c - t) * np.tanh((a[k] - t) / (c - t)))
soft_limit(mx.m[:int(DUR * fx.SR)], st["peak_to_rms_db"])
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); mx.mux(tmp, out, st["lufs"]); print("wrote", out)
