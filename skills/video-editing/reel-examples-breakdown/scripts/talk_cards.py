"""Examples breakdown look (9:16) from the user's own clips.

  Black frame, big bold title on top (*word* = yellow), the user's example clips one at a time in a rounded window,
  a yellow numbered pill with a short label per example, an optional small stat pill (user-typed only), progress dots;
  optional talking-head intro that shrinks into the window; cuts snapped to the music beat; music bed ducked under
  the intro voice.

Usage: python scripts/talk_cards.py PLAN.json [--preview]   (renders go to out/ beside the plan, or $REEL_OUT)
PLAN: {"look": "examples", "title", "intro": {"video","voice","seconds"} (optional), "accent": [caption words],
       "examples": [{"src","ss","label","stat": "", "seconds": optional}], "seconds_per": 3.0, "snap": true,
       "music": {"path","start"}, "clip_db": null, "style": optional style file, "out"}"""
import json, os, re, sys, hashlib, math
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

if len(sys.argv) < 2: raise SystemExit("usage: python scripts/talk_cards.py PLAN.json [--preview]")
PLAN_PATH = sys.argv[1]; plan = json.load(open(PLAN_PATH, encoding="utf-8")); PREVIEW = "--preview" in sys.argv
LOOK = plan.get("look", "examples")
if LOOK != "examples": raise SystemExit('this skill renders the "examples" look only (plan "look": "' + str(LOOK) + '")')
_sf = plan.get("style", "style.json"); _sp = fx.resolver(PLAN_PATH)(_sf)
st = json.load(open(_sp if os.path.exists(_sp) else os.path.join(HERE, _sf), encoding="utf-8"))
OUT = os.path.join(fx.out_dir(PLAN_PATH), plan["out"]); OUTD = os.path.dirname(OUT); os.makedirs(OUTD, exist_ok=True)
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"]); C = {k: tuple(v) for k, v in st["colors"].items()}
P = fx.resolver(PLAN_PATH)
accent = {fx.norm(w) for w in plan.get("accent", [])}

# ================================================================ shared helpers
def rounded_mask(w, h, r):
    m = Image.new("L", (int(w), int(h)), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, int(w) - 1, int(h) - 1], int(r), fill=255)
    return m

def ellipsize(text, font, maxw):
    if font.getlength(text) <= maxw: return text
    while text and font.getlength(text + "...") > maxw: text = text[:-1]
    return text.rstrip() + "..."

def wrap_words(text, font, maxw):
    lines, cur = [], ""
    for wd in text.split():
        t = (cur + " " + wd).strip()
        if cur and font.getlength(t.replace("*", "")) > maxw: lines.append(cur); cur = wd
        else: cur = t
    return lines + ([cur] if cur else [])

def title_layer(text, kind, size, max_lines, maxw, cy, col, hot_col, shadow=True):
    """full-frame RGBA layer with a centred title; *word* marks accent words; shrinks until it fits max_lines"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if not text: return lay, cy, cy
    while True:
        ft = F(kind, size); lines = wrap_words(text, ft, maxw)
        if len(lines) == 2:     # balance a 2-line title (split where the longer line is shortest)
            toks = text.split(); lw = lambda ts: ft.getlength(" ".join(ts).replace("*", ""))
            best = min(range(1, len(toks)), key=lambda k: max(lw(toks[:k]), lw(toks[k:])))
            if max(lw(toks[:best]), lw(toks[best:])) <= maxw: lines = [" ".join(toks[:best]), " ".join(toks[best:])]
        if (len(lines) <= max_lines and all(ft.getlength(l.replace("*", "")) <= maxw for l in lines)) or size <= 40: break
        size -= 3
    if len(lines) > max_lines:
        print(f"warning: the title needs {len(lines)} lines; only {max_lines} are shown"); lines = lines[:max_lines]
    lh = int(size * 1.13); y0 = cy - lh * len(lines) / 2; y = y0
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh); d = ImageDraw.Draw(lay); hot = False
    for ln in lines:
        toks = ln.split(); sp = ft.getlength(" ")
        x = W / 2 - (sum(ft.getlength(s.replace("*", "")) for s in toks) + sp * (len(toks) - 1)) / 2
        for s in toks:
            if s.startswith("*"): hot = True
            txt = s.replace("*", ""); c = hot_col if hot else col
            if shadow: ds.text((x + 2, y + 6), txt, font=ft, fill=(0, 0, 0, 200))
            d.text((x, y), txt, font=ft, fill=c + (255,)); x += ft.getlength(txt) + sp
            if s.endswith("*"): hot = False
        y += lh
    if shadow:
        sh = sh.filter(ImageFilter.GaussianBlur(9)); sh.alpha_composite(lay); lay = sh
    return lay, y0, y

def music_track(dur, env_fn=None):
    m = plan.get("music")
    if not m: return None
    a = fx.load_audio(P(m["path"]), float(m.get("start", 0)), dur)
    if not len(a): print("warning: the music file gave no audio"); return None
    n = len(a); fi, fo = int(0.3 * fx.SR), int(1.2 * fx.SR)
    if n > fi + fo: a[:fi] *= np.linspace(0, 1, fi)[:, None]; a[-fo:] *= np.linspace(1, 0, fo)[:, None]
    if env_fn is not None: a *= env_fn(np.arange(n) / fx.SR)[:, None]
    return a

SF = {k: fx.load_audio(P(v)) for k, v in st["sfx"].items()}
def sfx(mix, kind, t, dur):
    name = st["sfx_for"].get(kind)
    if name and 0 <= t < dur - 0.1: mix.add(SF[name], max(0, t - 0.02), st["sfx_db"][name])

def caption_groups(words, CA):
    raw, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= CA["max_words"] or w["w"].endswith((".", ",", "?", "!")): raw.append(cur); cur = []
    if cur: raw.append(cur)
    groups = []
    def add(g):
        fc = F(CA.get("font", "cap"), CA["size"]); wd = sum(fc.getlength(x["w"].strip(",.")) for x in g) + fc.getlength(" ") * (len(g) - 1)
        size = CA["size"] if wd <= CA["max_w"] * W else int(CA["size"] * CA["max_w"] * W / wd)
        if size < CA["size"] * 0.7 and len(g) > 1: add(g[:len(g) // 2]); add(g[len(g) // 2:]); return
        groups.append({"w": g, "size": size})
    for g in raw: add(g)
    return groups

def group_at(groups, t):
    for k, g in enumerate(groups):
        nxt = groups[k + 1]["w"][0]["t0"] - 0.05 if k + 1 < len(groups) else 1e9
        if g["w"][0]["t0"] - 0.05 <= t <= min(g["w"][-1]["t1"] + 0.3, nxt): return g

STOP = set("a an the and or but so to of in on at for with as is are was were be been am i you he she it we they me my your our "
           "his her its their this that these those here there do did does have has had not no just than then from by up out over "
           "into about if when what who how all very really also".split())
def key_of(g):
    k = [w for w in g if fx.norm(w["w"]) in accent]
    if k or accent: return k
    cand = [w for w in g if fx.norm(w["w"]) and fx.norm(w["w"]) not in STOP]
    if not cand: return []
    num = [w for w in cand if any(ch.isdigit() for ch in w["w"])]
    return [num[0] if num else max(cand, key=lambda w: len(fx.norm(w["w"])))]

CAPC = {}
def draw_caption(lay, groups, t, CA, kind, col, key_col, stroke=0, alpha=1.0):
    g = group_at(groups, t)
    if not g: return
    keys = key_of(g["w"]); fc = F(kind, g["size"]); sp = fc.getlength(" "); txt = [w["w"].strip(",.") for w in g["w"]]
    x = W / 2 - (sum(fc.getlength(s) for s in txt) + sp * (len(txt) - 1)) / 2
    for s, w in zip(txt, g["w"]):
        a = fx.ease_out((t - w["t0"] + 0.05) / 0.14)
        if a > 0:
            ck = (s, w in keys, g["size"], kind)
            if ck not in CAPC:
                CAPC[ck] = fx.text_img(s, fc, key_col if w in keys else col, stroke=stroke, stroke_fill=C["shadow"], shadow=(0, 0, 0), glow_px=CA["glow_px"])
            fx.paste(lay, CAPC[ck], x + fc.getlength(s) / 2, CA["y"] + 8 * (1 - a), 1, 0, a * alpha)
        x += fc.getlength(s) + sp

def finish(img, lay, split=None):
    """composite only the drawn areas of the layer (optionally as two bands split at y, so an empty middle is skipped)"""
    img = np.ascontiguousarray(img).copy()
    for a, b in ([(0, int(split)), (int(split), H)] if split else [(0, H)]):
        bb = lay.crop((0, a, W, b)).getbbox()
        if not bb: continue
        x0, y0, x1, y1 = bb[0], bb[1] + a, bb[2], bb[3] + a
        img[y0:y1, x0:x1] = fx.composite(img[y0:y1, x0:x1], lay.crop((x0, y0, x1, y1)))
    return img

def load_bgr(path):
    a = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    if a is None: raise SystemExit("cannot read image " + path)
    return a

# ================================================================ EXAMPLES BREAKDOWN
def run_examples():
    E = st["examples"]; WN, T, PL, STT, DT, CU, IN, CA = E["window"], E["title"], E["pill"], E["stat"], E["dots"], E["cut"], E["intro"], E["caption"]
    WX, WY, WW, WH = WN["x"], WN["y"], WN["w"], WN["h"]
    exs = [dict(x) for x in plan.get("examples", [])]
    if not exs: raise SystemExit("plan has no examples")
    if len(exs) > 9: raise SystemExit("use at most 9 examples")
    intro = plan.get("intro") or {}
    TI = 0.0; words = []
    if intro.get("video"):
        iv = P(intro["video"]); ivo = P(intro.get("voice") or intro["video"])
        TI = float(intro.get("seconds") or 3.0); TI = min(TI, fx.duration(iv))
        words = [w for w in fx.transcribe(ivo, os.path.join(OUTD, "words.json")) if w["t0"] < TI - 0.05]
        for w in words: w["t1"] = min(w["t1"], TI)
    per = float(plan.get("seconds_per") or E["seconds"])
    bounds = [TI]
    for x in exs: bounds.append(bounds[-1] + max(E["min_seconds"], float(x.get("seconds") or per)))
    # snap the cuts between examples (not the intro end) to the nearest music beat
    if plan.get("music") and plan.get("snap", True) and len(bounds) > 2:
        try: bt = fx.beats(P(plan["music"]["path"]), float(plan["music"].get("start", 0)), bounds[-1] + 2)
        except Exception as e: bt = []; print("note: beat detection failed, cuts not snapped:", e)
        for k in range(1, len(bounds)):
            near = [b for b in bt if abs(b - bounds[k]) <= E["snap"] and b - bounds[k - 1] >= E["min_seconds"]]
            if near: bounds[k] = min(near, key=lambda b: abs(b - bounds[k]))
    DUR = bounds[-1]; N = int(round(DUR * FPS))
    for k, x in enumerate(exs): x["t0"], x["t1"] = bounds[k], bounds[k + 1]
    print("timeline:", f"intro 0-{TI:.2f}" if TI else "no intro", [(x.get("label", ""), round(x["t0"], 2), round(x["t1"], 2)) for x in exs])

    BG = np.empty((H, W, 3), np.uint8); BG[:] = C["bg"][::-1]
    TITLE, _, tbot = title_layer(plan.get("title", ""), "title", T["size"], T["max_lines"], T["max_w"], T["y"], C["white"], C["yellow"], shadow=False)
    if tbot > WY - PL["h"] / 2 - 10: print("note: the title reaches the pill row; shorten it")
    WMASK = np.asarray(rounded_mask(WW, WH, WN["r"]), np.float32)[..., None] / 255
    FRAME = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(FRAME).rounded_rectangle([WX - WN["border"], WY - WN["border"], WX + WW + WN["border"] - 1, WY + WH + WN["border"] - 1],
                                            WN["r"] + WN["border"], outline=C["line"] + (255,), width=WN["border"])

    def pill_img(n, label):
        h = PL["h"]; fp = F("pill", PL["size"]); fn = F("num", PL["num_size"])
        lab = ellipsize(label, fp, PL["max_w"] - h - 60) if label else ""
        w = int(h + (fp.getlength(lab) + 40 if lab else 0)) if lab else h
        im = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([6, 12, w + 6, h + 12], h // 2, fill=(0, 0, 0, 120))
        d.rounded_rectangle([2, 2, w + 2, h + 2], h // 2, fill=C["yellow"] + (255,))
        d.ellipse([10, 10, h - 6, h - 6], fill=C["ink"] + (255,)); num = str(n)
        d.text((2 + h / 2, 2 + h / 2), num, font=fn, fill=C["yellow"] + (255,), anchor="mm")
        if lab: d.text((h + 14, 2 + h / 2), lab, font=fp, fill=C["ink"] + (255,), anchor="lm")
        return im, h + 4
    def stat_img(text):
        fs = F("stat", STT["size"]); h = STT["h"]; text = ellipsize(text, fs, WW - 2 * STT["x"] - 40); w = int(fs.getlength(text) + 44)
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=C["stat_bg"] + (175,), outline=(255, 255, 255, 60), width=2)
        d.text((w / 2, h / 2), text, font=fs, fill=C["white"] + (255,), anchor="mm"); return im
    for k, x in enumerate(exs):
        x["pill"], x["circle"] = pill_img(k + 1, (x.get("label") or "").strip())
        x["stat_im"] = stat_img(x["stat"].strip()) if (x.get("stat") or "").strip() else None
        if not os.path.exists(P(x["src"])): raise SystemExit("clip not found: " + x["src"])

    groups = caption_groups(words, dict(CA, font="cap_bold")) if words else []
    TD = np.clip(1 - np.arange(H, dtype=np.float32) / IN["dim_reach"], 0, 1)[:, None, None] ** 1.3 * IN["top_dim"]

    def window_content(x, f, t):
        lt = t - x["t0"]; z = CU["zoom_from"] - (CU["zoom_from"] - 1) * fx.ease_out(lt / CU["zoom_t"]) + CU["push"] * (t - x["t0"]) / max(0.5, x["t1"] - x["t0"])
        if z > 1.001: f = fx.zoom(f, z)
        fl = CU["flash"] * fx.clamp01(1 - lt / CU["flash_t"])
        if fl > 0.01: f = (f + (255 - f.astype(np.float32)) * fl).astype(np.uint8)
        return f

    def place_window(img, f, rx, ry, rw, rh, r):
        rw, rh = int(rw), int(rh)
        if rw < 4 or rh < 4: return
        src = cv2.resize(f, (rw, rh), interpolation=cv2.INTER_AREA) if (f.shape[1], f.shape[0]) != (rw, rh) else f
        m = WMASK if (rw, rh) == (WW, WH) and r == WN["r"] else np.asarray(rounded_mask(rw, rh, r), np.float32)[..., None] / 255
        x0, y0 = int(rx), int(ry); sub = img[y0:y0 + rh, x0:x0 + rw]; hh, ww = sub.shape[:2]
        img[y0:y0 + hh, x0:x0 + ww] = (sub * (1 - m[:hh, :ww]) + src[:hh, :ww] * m[:hh, :ww]).astype(np.uint8)

    def frame_at(i, t, intro_f=None, clip_f=None):
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if TI and t < TI:
            sh0 = TI - IN["shrink"]
            if t < sh0:      # full-frame talking head, top dimmed under the title, captions
                img = (intro_f * (1 - TD)).astype(np.uint8)
                lay.alpha_composite(TITLE); draw_caption(lay, groups, t, CA, "cap_bold", C["white"], C["yellow"], stroke=CA["stroke"])
                return finish(img, lay)
            q = fx.ease_io((t - sh0) / IN["shrink"]); img = BG.copy()
            rx, ry, rw, rh = WX * q, WY * q, W + (WW - W) * q, H + (WH - H) * q
            place_window(img, intro_f, rx, ry, rw, rh, max(1, WN["r"] * q))
            lay.alpha_composite(TITLE); return finish(img, lay)
        k = next((j for j, x in enumerate(exs) if x["t0"] <= t < x["t1"]), len(exs) - 1); x = exs[k]; lt = t - x["t0"]
        img = BG.copy(); place_window(img, window_content(x, clip_f, t), WX, WY, WW, WH, WN["r"])
        lay.alpha_composite(TITLE); lay.alpha_composite(FRAME)
        # numbered pill: circle pops, then the label slides open
        pim, circ = x["pill"], x["circle"]; px = WX + PL["x"]; py = WY - PL["h"] / 2 - 2
        p = fx.clamp01(lt / PL["pop"]); sc = max(0.05, fx.back_out(p, 2.2)); op = fx.ease_out((lt - 0.12) / PL["open"])
        vis_w = int(circ + 16 + (pim.width - circ - 16) * op)
        crop = pim.crop((0, 0, max(circ + 16, vis_w), pim.height))
        if sc < 0.999: fx.paste(lay, crop, px + crop.width / 2, py + pim.height / 2, sc, 0, fx.clamp01(p * 4))
        else: lay.alpha_composite(crop, (int(px), int(py)))
        if x["stat_im"] is not None:
            a = fx.ease_out((lt - STT["delay"]) / STT["fade"])
            if a > 0: fx.paste(lay, x["stat_im"], WX + STT["x"] + x["stat_im"].width / 2, WY + WH - STT["y_from_bottom"] - STT["h"] / 2 + 14 * (1 - a), 1, 0, a)
        if len(exs) > 1:   # progress dots
            d = ImageDraw.Draw(lay); n = len(exs); x0 = W / 2 - DT["gap"] * (n - 1) / 2
            for j in range(n):
                cx = x0 + j * DT["gap"]; r = DT["r"] * (1.25 if j == k else 1)
                d.ellipse([cx - r, DT["y"] - r, cx + r, DT["y"] + r], fill=(C["yellow"] if j <= k else C["dot"]) + (255,))
        return finish(img, lay)

    def clip_frames(x, n, start_skip=0):
        return fx.read_clip(P(x["src"]), float(x.get("ss", 0)) + start_skip / FPS, n, WW, WH, FPS)

    if PREVIEW:
        want = []
        if TI: want += [(round(TI * 0.5, 2), None), (round(TI - IN["shrink"] * 0.5, 2), None)]
        for k, x in enumerate(exs): want.append((round(x["t0"] + 0.6, 2), k))
        want.append((round(DUR - 0.15, 2), len(exs) - 1)); want = want[:8]; shots = []
        for t, k in want:
            if k is None: shots.append(frame_at(0, t, intro_f=fx.grab(P(intro["video"]), t, W, H)))
            else:
                x = exs[k]; f = clip_frames(x, 1, int((t - x["t0"]) * FPS))[0]; shots.append(frame_at(0, t, clip_f=f))
        fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 4, [f"{t:.1f}s" for t, _ in want]); print("preview", len(shots), "frames"); return

    tmp = os.path.join(OUTD, "_video_examples.mp4"); enc = fx.Encoder(tmp, W, H, FPS); i = 0
    if TI:
        SRC = fx.Stream(P(intro["video"]), W, H, FPS)
        while i / FPS < TI and i < N: enc.write(frame_at(i, i / FPS, intro_f=SRC.next())); i += 1
        SRC.close()
    for x in exs:
        n = max(0, int(round(x["t1"] * FPS)) - i)
        if n <= 0: continue
        fr = clip_frames(x, n)
        for f in fr: enc.write(frame_at(i, i / FPS, clip_f=f)); i += 1
    enc.close(); DUR = i / FPS
    mix = fx.Mix(DUR)
    if TI:
        mix.add(fx.load_audio(P(intro.get("voice") or intro["video"]), 0, TI), 0, -1)
    def env(tt):
        lo, hi = 10 ** (E["music_under_db"] / 20), 10 ** (E["music_db"] / 20)
        if not TI: return np.full_like(tt, hi)
        return lo + (hi - lo) * np.clip((tt - (TI - 0.15)) / 0.35, 0, 1)
    mus = music_track(DUR, env)
    if mus is not None: mix.add(mus, 0, 0, normalize=False)
    if plan.get("clip_db") is not None:
        for x in exs:
            a = fx.load_audio(P(x["src"]), float(x.get("ss", 0)), x["t1"] - x["t0"])
            if len(a): mix.add(a, x["t0"], float(plan["clip_db"]))
    if TI: sfx(mix, "intro_out", TI - IN["shrink"], DUR)
    for k, x in enumerate(exs):
        if k or TI: sfx(mix, "cut", x["t0"] - 0.03, DUR)
        sfx(mix, "pill", x["t0"] + 0.12, DUR)
    _o = fx.free_path(OUT); mix.mux(tmp, _o, st["lufs"]); print("wrote", _o, f"{DUR:.2f}s")

run_examples()
