"""Device / website showcase renderer (9:16).
mode "site":   brand-colour frame (soft radial gradient + subtle grid), bold auto-fit title (2 lines max),
               a desktop browser mockup (traffic-light dots, address bar) and a phone mockup (notch island) overlapping at
               bottom-right; both scroll full-page screenshots with eased moves and pauses; pills pop in, small site tag,
               gentle parallax float.
mode "launch": b-roll clips darkened in the background, big monospace title typed in with a blinking cursor, then a
               tilted (2.5D perspective) terminal/screen card with an image or a screen recording that slides in and
               slowly rotates flatter; small caption pill.
Usage: python scripts/showcase.py PLAN.json [--preview]   (renders go to out/ beside the plan, or $REEL_OUT)"""
import json, os, sys, math, re, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
plan = json.load(open(sys.argv[1], encoding="utf-8")); PREVIEW = "--preview" in sys.argv
OUTD = os.path.dirname(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); os.makedirs(OUTD, exist_ok=True)
st = json.load(open(os.path.join(HERE, plan.get("style", "style.json")), encoding="utf-8"))
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"]); C = {k: tuple(v) if isinstance(v[0], int) else [tuple(x) for x in v] for k, v in st["colors"].items()}
P = fx.resolver(sys.argv[1])
MODE = plan.get("mode", "site"); DUR = float(plan.get("seconds", 12)); N = int(round(DUR * FPS))
IMG_EXT = (".png", ".jpg", ".jpeg")

def hex_rgb(h):
    h = (h or "#2F5BEA").strip().lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h): raise SystemExit("colour must be a hex value like #2F5BEA")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
BRAND = hex_rgb(plan.get("color")); LUM = (0.2126 * BRAND[0] + 0.7152 * BRAND[1] + 0.0722 * BRAND[2]) / 255
TEXT = C["dark_text"] if LUM > 0.62 else C["light_text"]
# dot / accent colours chosen by contrast: very light brand -> dark dot on white pills; very dark brand -> fixed bright accent
CT = st.get("contrast", {"light_lum": 0.6, "dark_lum": 0.15, "dark_accent": [57, 217, 138]})
PILL_DOT = C["dark_text"] if LUM > CT["light_lum"] else BRAND
ACCENT = tuple(CT["dark_accent"]) if LUM < CT["dark_lum"] else (BRAND if LUM > 0.35 else tuple(int(c * 0.45 + 255 * 0.55) for c in BRAND))
ACCENT_DOT = C["dark_text"] if (0.2126 * ACCENT[0] + 0.7152 * ACCENT[1] + 0.0722 * ACCENT[2]) / 255 > CT["light_lum"] else ACCENT   # dot on the white caption pill

# ------------------------------------------------------------------ small compositing helpers (BGR uint8 frame, float alpha)
def over(img, bgr, a, x, y, k=1.0):
    """alpha-composite tile (bgr uint8/float, a float HxW 0..1) onto img at integer x, y with clipping."""
    if k <= 0.005: return
    h, w = a.shape[:2]; x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0: return
    al = a[y0 - y:y1 - y, x0 - x:x1 - x]; al = np.ascontiguousarray(al * k if k < 0.999 else al, np.float32)
    reg = np.ascontiguousarray(img[y0:y1, x0:x1])
    src = np.zeros_like(reg) if np.isscalar(bgr) else np.ascontiguousarray(bgr[y0 - y:y1 - y, x0 - x:x1 - x], np.uint8)
    img[y0:y1, x0:x1] = cv2.blendLinear(src, reg, al, np.float32(1) - al)   # fast per-pixel alpha blend

def pil_to(im):   # PIL RGBA -> (bgr uint8, alpha float)
    a = np.asarray(im); return np.ascontiguousarray(a[..., 2::-1]), a[..., 3].astype(np.float32) / 255

def rmask(w, h, r):
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], r, fill=255)
    return np.asarray(m).astype(np.float32) / 255

def shadow_of(a, blur):
    pad = blur * 2; s = np.pad(a, pad); sm = cv2.resize(s, (s.shape[1] // 4, s.shape[0] // 4), interpolation=cv2.INTER_AREA)
    sm = cv2.GaussianBlur(sm, (0, 0), blur / 4); return cv2.resize(sm, (s.shape[1], s.shape[0])), pad

def pill(text, size, bg, fg, pad_x, h, dot=None, alpha=1.0):
    f = F("ui_bold", size); tw = int(f.getlength(text)); dw = int(size * 0.9) if dot else 0
    im = Image.new("RGBA", (tw + 2 * pad_x + dw, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, im.width - 1, h - 1], h // 2, fill=bg + (int(255 * alpha),))
    if dot: r = size * 0.22; cx = pad_x + r; d.ellipse([cx - r, h / 2 - r, cx + r, h / 2 + r], fill=dot + (255,))
    bb = f.getbbox(text); d.text((pad_x + dw, (h - (bb[3] + bb[1])) / 2), text, font=f, fill=fg + (255,))
    return im

def ellipsize(f, s, max_w):
    if f.getlength(s) <= max_w: return s
    while s and f.getlength(s.rstrip() + "…") > max_w: s = s[:-1]
    return s.rstrip() + "…"

def wrap(text, f, max_w, prefix=""):
    """greedy word wrap; any token wider than max_w is hard-split by characters; the prefix never sits alone on a line."""
    lines, cur = [], prefix
    for w in text.split():
        sep = "" if cur in ("", prefix) else " "
        if f.getlength(cur + sep + w) <= max_w: cur += sep + w; continue
        if cur not in ("", prefix): lines.append(cur); cur = ""; sep = ""
        while f.getlength(cur + w) > max_w:          # token too long even on its own line: split it
            k = 1
            while k < len(w) and f.getlength(cur + w[:k + 1]) <= max_w: k += 1
            lines.append(cur + w[:k]); w = w[k:]; cur = ""
        cur += w
    if cur not in ("", prefix) or not lines: lines.append(cur)
    return lines

def fit_lines(text, kind, max_size, min_size, max_w, max_lines=2, prefix=""):
    """shrink until the wrapped text fits in max_lines; at the smallest size extra lines are cut and the last ends with '…'."""
    size = max_size
    while True:
        f = F(kind, size); lines = wrap(text, f, max_w, prefix)
        if len(lines) <= max_lines: return lines, size
        if size <= min_size:
            print(f"warning: title needs {len(lines)} lines at the smallest size; cut to {max_lines} with an ellipsis - shorten it")
            lines = lines[:max_lines]; last = lines[-1].rstrip()
            lines[-1] = last + "…" if f.getlength(last + "…") <= max_w else ellipsize(f, last + "……", max_w)
            return lines, size
        size = max(min_size, int(size * 0.94))

def pill_fit(text, size, min_size, max_w, pad_x, dot):
    """largest font size (down to min_size) at which the pill fits max_w; then ellipsis."""
    s = size
    while True:
        f = F("ui_bold", s); extra = 2 * pad_x + (int(s * 0.9) if dot else 0)
        if f.getlength(text) + extra <= max_w or s <= min_size: return ellipsize(f, text, max_w - extra), s
        s = max(min_size, s - 2)

def load_img(path, what):
    """PIL load (handles Unicode paths); transparency flattened onto white; returns BGR uint8."""
    try: im = Image.open(path); im.load()
    except Exception: raise SystemExit(f"cannot read {what} {path}")
    im = im.convert("RGBA"); bgw = Image.new("RGBA", im.size, (255, 255, 255, 255)); bgw.alpha_composite(im)
    return np.ascontiguousarray(np.asarray(bgw.convert("RGB"))[..., ::-1])

def lum(c): return (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255

def zoom_scale(bgr, a, s):
    if abs(s - 1) < 0.01: return bgr, a
    w, h = max(1, int(a.shape[1] * s)), max(1, int(a.shape[0] * s))
    return cv2.resize(bgr, (w, h), interpolation=cv2.INTER_LINEAR), cv2.resize(a, (w, h), interpolation=cv2.INTER_LINEAR)

SFX = []   # (name, t)
music = plan.get("music")
BEATS = []
if music and MODE == "site" and not PREVIEW:
    try: BEATS = fx.beats(P(music["path"]), music.get("start", 0), DUR + 1)
    except Exception as e: print("beat detection skipped:", e)
def snap(t, win=0.3):
    if not BEATS: return t
    b = min(BEATS, key=lambda x: abs(x - t)); return b if abs(b - t) <= win else t

def probe_dur(path):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True)
        return float(r.stdout.strip())
    except Exception: return None

# ================================================================== SITE MODE
def build_site():
    S = st["site"]; T = S["timing"]
    # background: radial gradient from the brand colour + subtle grid
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.clip(np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * 0.38) / H) ** 2) / 0.75, 0, 1)
    base = np.float32(BRAND[::-1]) * (1 + S["bg_gradient"] * (1 - d[..., None]) ** 2) * (1 - S["bg_edge_dark"] * d[..., None] ** 1.6)
    G0 = np.clip(base, 0, 255); line = np.float32((255, 255, 255) if LUM <= 0.62 else (0, 0, 0)); ga = S["grid_alpha"]
    G1 = np.clip(G0 * (1 - ga) + line * ga, 0, 255).astype(np.uint8); G0 = G0.astype(np.uint8); gp = S["grid_px"]
    rows = (np.arange(H) % gp) < 2; cols = (np.arange(W) % gp) < 2; BG = G0.copy(); BG[rows] = G1[rows]; BG[:, cols] = G1[:, cols]
    def background(t): return BG.copy()   # static (a moving grid would defeat the static-layer cache below)

    # title (2 lines max, auto-fit) as separate line tiles
    ti = S["title"]; lines, size = fit_lines(plan.get("title", ""), "title", ti["max_size"], ti["min_size"], ti["max_width"])
    ft = F("title", size); title_tiles = []; y = ti["y"]
    for ln in lines:
        im = fx.text_img(ln, ft, TEXT, shadow=(0, 0, 0) if TEXT == C["light_text"] else None, glow_px=8)
        b, a = pil_to(im); title_tiles.append((b, a, W / 2 - im.width / 2, y)); y += int(size * ti["line_gap"])

    # desktop browser mockup
    D = S["desktop"]; dw, dh, bar, r = D["w"], D["h"], D["bar"], D["radius"]
    ov = Image.new("RGBA", (dw, dh), (0, 0, 0, 0)); g = ImageDraw.Draw(ov)
    g.rounded_rectangle([0, 0, dw - 1, bar + r], r, fill=C["chrome"] + (255,)); g.rectangle([0, r, dw - 1, bar], fill=C["chrome"] + (255,))
    g.line([0, bar, dw, bar], fill=(210, 212, 218, 255), width=2)
    for k, col in enumerate(C["dots"]): cx = 34 + 30 * k; g.ellipse([cx - 9, bar / 2 - 9, cx + 9, bar / 2 + 9], fill=col + (255,))
    aw = int(dw * D["address_w"]); ax = (dw - aw) // 2; ah = int(bar * 0.58)
    g.rounded_rectangle([ax, (bar - ah) // 2, ax + aw, (bar + ah) // 2], ah // 2, fill=C["address"] + (255,))
    fa = F("ui", D["address_size"]); addr = plan.get("address", "")
    while fa.getlength(addr) > aw - 40 and len(addr) > 4: addr = addr[:-2] + "…" if not addr.endswith("…") else addr[:-2] + "…"
    bb = fa.getbbox(addr); g.text((dw / 2 - fa.getlength(addr) / 2, bar / 2 - (bb[3] + bb[1]) / 2), addr, font=fa, fill=C["address_text"] + (255,))
    dov_b, dov_a = pil_to(ov); d_body = rmask(dw, dh, r); d_sh, d_pad = shadow_of(d_body, st["site"]["shadow"]["blur"])
    src = load_img(P(plan["desktop"]), "desktop screenshot")
    page_d = cv2.resize(src, (dw, int(src.shape[0] * dw / src.shape[1])), interpolation=cv2.INTER_AREA)

    # phone mockup
    Pp = S["phone"]; pw, ph, bz, pr = Pp["w"], Pp["h"], Pp["bezel"], Pp["radius"]
    sw, sh_s = pw - 2 * bz, ph - 2 * bz
    po = Image.new("RGBA", (pw, ph), (0, 0, 0, 0)); g = ImageDraw.Draw(po)
    g.rounded_rectangle([0, 0, pw - 1, ph - 1], pr, fill=C["bezel"] + (255,))
    hole = Image.new("L", (pw, ph), 255); ImageDraw.Draw(hole).rounded_rectangle([bz, bz, bz + sw - 1, bz + sh_s - 1], pr - bz, fill=0)
    po.putalpha(Image.fromarray(np.minimum(np.asarray(po.getchannel("A")), np.asarray(hole))))
    g = ImageDraw.Draw(po); iw, ih = Pp["island_w"], Pp["island_h"]
    g.rounded_rectangle([pw / 2 - iw / 2, bz + 14, pw / 2 + iw / 2, bz + 14 + ih], ih // 2, fill=C["bezel"] + (255,))
    g.rounded_rectangle([1, 1, pw - 2, ph - 2], pr, outline=(70, 72, 80, 255), width=2)
    pov_b, pov_a = pil_to(po); p_body = rmask(pw, ph, pr); p_sh, p_pad = shadow_of(p_body, st["site"]["shadow"]["blur"])
    if plan.get("mobile"): ms = load_img(P(plan["mobile"]), "mobile screenshot")
    else:   # no mobile screenshot: whole desktop page shrunk to phone width ("fit", default), or a left / centre crop
        fb = plan.get("mobile_fallback", Pp.get("fallback", "fit")); cw = int(src.shape[1] * Pp["crop_frac"])
        if fb == "crop": x0 = (src.shape[1] - cw) // 2; ms = src[:, x0:x0 + cw]
        elif fb == "left": ms = src[:, :cw]
        else: ms = src
    page_m = cv2.resize(ms, (sw, int(ms.shape[0] * sw / ms.shape[1])), interpolation=cv2.INTER_AREA)

    # pills + tag
    pl = S["pills"]; pills = []
    pmax = min(pl.get("max_w", 9999), Pp["x"] - pl["x"] - 24)   # never run under the phone
    if len(plan.get("pills", [])) > 3: print("warning: only the first 3 pills are shown")
    for k, txt in enumerate(plan.get("pills", [])[:3]):
        dot = PILL_DOT if k == 0 else None; txt, sz = pill_fit(txt, pl["size"], pl.get("min_size", 30), pmax, pl["pad_x"], dot)
        im = pill(txt, sz, C["pill_bg"], C["pill_text"], pl["pad_x"], pl["h"], dot=dot)
        pills.append(pil_to(im) + (pl["x"], pl["y"] + k * (pl["h"] + pl["gap"]), pl["first_at"] + k * pl["step"]))
    tag = None
    if plan.get("tag"):
        tg = S["tag"]; tmax = min(tg.get("max_w", 9999), Pp["x"] - tg["x"] - 24)
        txt, sz = pill_fit(plan["tag"], tg["size"], tg.get("min_size", 24), tmax, 24, True)
        im = pill(txt, sz, C["tag_bg"], (255, 255, 255), 24, int(tg["size"] * 1.9), dot=(255, 255, 255), alpha=0.42)
        tag = pil_to(im) + (tg["x"], tg["y"], tg["at"])

    # scroll keyframes (moves with eased pauses); phone lags behind the desktop
    M = max(1, int(plan.get("scroll_moves", 3))); a0 = T["scroll_start"]; span = max(1.0, DUR - T["end_pause"] - a0); seg = span / M
    win = min(0.3, 0.25 * seg)
    def keys(lag):
        ks = [(0.0, 0.0)]
        for i in range(M):   # snapped to a nearby beat, but always after the previous key (monotonic)
            s0 = max(snap(a0 + i * seg + lag, win), ks[-1][0] + 0.05); ks += [(s0, i / M), (s0 + T["move_frac"] * seg, (i + 1) / M)]
        return ks
    kd, kp = keys(0.0), keys(seg * 0.35)
    for t, _ in kd[1::2]: SFX.append(("click", t))
    def scroll(ks, t):
        for (t0, a), (t1, b) in zip(ks, ks[1:]):
            if t0 <= t <= t1: return a + (b - a) * fx.ease_io((t - t0) / max(t1 - t0, 1e-3))
        return ks[-1][1] if t > ks[-1][0] else 0.0
    SFX.extend([("whoosh", T["desktop_at"] - 0.1), ("whoosh", T["phone_at"] - 0.1)] + [("pop", p[4]) for p in pills] + ([("pop", tag[4])] if tag else []))
    sh = S["shadow"]; fl = S["float"]

    static = {}
    t_settled = max([T["title_at"] + len(title_tiles) * ti["stagger"] + 0.6] + [p[4] + 0.4 for p in pills] + ([tag[4] + 0.4] if tag else []))
    def flat(t):   # background + title + pills + tag; cached once every animation on it has finished
        if t >= t_settled and "img" in static: return static["img"].copy()
        img = background(t)
        for k, (b, a, x, y) in enumerate(title_tiles):
            p = fx.ease_out((t - T["title_at"] - k * ti["stagger"]) / 0.55); over(img, b, a, x, y + (1 - p) * 50, p)
        for (b, a, x, y, at) in pills + ([tag] if tag else []):
            q = fx.clamp01((t - at) / 0.35)
            if q > 0:
                bb, aa = zoom_scale(b, a, 0.6 + 0.4 * fx.back_out(q))
                over(img, bb, aa, x + (a.shape[1] - aa.shape[1]) / 2, y + (a.shape[0] - aa.shape[0]) / 2, min(1, q * 2))
        if t >= t_settled: static["img"] = img.copy()
        return img

    def frame(t):
        img = flat(t)
        # desktop
        p = fx.ease_out((t - T["desktop_at"]) / T["in_s"])
        if p > 0:
            fy = math.sin(2 * math.pi * fl["hz"] * t) * fl["desktop_px"]; x, y = D["x"], D["y"] + (1 - p) * 160 + fy
            tile = np.empty((dh, dw, 3), np.uint8); vh = dh - bar; sy = int(scroll(kd, t) * max(0, page_d.shape[0] - vh))
            cut = page_d[sy:sy + vh]; tile[bar:bar + len(cut)] = cut; tile[bar + len(cut):] = 255; tile[:bar] = dov_b[:bar]
            al = d_body * p
            over(img, 0, d_sh, x - d_pad, y - d_pad + sh["dy"], sh["alpha"] * p)
            over(img, tile, al, x, y)   # chrome bar already copied in; body mask gives the rounded corners
        # phone
        p = fx.back_out(fx.clamp01((t - T["phone_at"]) / T["in_s"]), 1.2)
        if t > T["phone_at"]:
            fy = math.sin(2 * math.pi * fl["hz"] * t + 1.3) * fl["phone_px"]; x, y = Pp["x"] + (1 - p) * 520, Pp["y"] + fy
            tile = np.zeros((ph, pw, 3), np.uint8); sy = int(scroll(kp, t) * max(0, page_m.shape[0] - sh_s)); cut = page_m[sy:sy + sh_s]
            tile[bz:bz + len(cut), bz:bz + sw] = cut; tile[bz + len(cut):ph - bz, bz:bz + sw] = 255
            k_ = fx.clamp01((t - T["phone_at"]) / 0.25)
            over(img, 0, p_sh, x - p_pad, y - p_pad + sh["dy"], sh["alpha"] * k_)
            tb = cv2.blendLinear(pov_b, tile, pov_a, np.float32(1) - pov_a); over(img, tb, p_body, x, y, k_)
        fo = fx.clamp01((t - (DUR - S["timing"]["fade_out"])) / S["timing"]["fade_out"])
        return (img * (1 - fo)).astype(np.uint8) if fo > 0 else img
    return frame, [0.7, 1.5, 2.3, 3.6, DUR * 0.5, DUR * 0.72, DUR - 0.9] + [kd[3][0] if len(kd) > 3 else DUR * 0.4]

# ================================================================== LAUNCH MODE
class Reader:
    """sequential half-res reader for one b-roll clip from ss seconds"""
    def __init__(self, path, ss, w, h):
        self.w, self.h = w, h
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{ss:.3f}", "-i", path, "-vf",
                                   f"fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}", "-an", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); self.last = None
    def next(self):
        b = self.p.stdout.read(self.w * self.h * 3)
        if len(b) == self.w * self.h * 3: self.last = np.frombuffer(b, np.uint8).reshape(self.h, self.w, 3)
        return self.last   # None until the first frame arrives; bg() then falls back
    def close(self): self.p.kill()

def rot3(rx, ry, rz):
    rx, ry, rz = map(math.radians, (rx, ry, rz))
    X = np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]])
    Y = np.array([[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]])
    Z = np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
    return Z @ Y @ X

def build_launch():
    S = st["launch"]; clips = plan.get("clips") or []
    if not clips: raise SystemExit("launch mode needs at least one b-roll clip")
    seg = DUR / len(clips); accent = ACCENT
    # probe each clip once: clamp a start past the end, loop a clip that is shorter than its share
    spans = []
    for c in clips:
        d = probe_dur(P(c["src"])); ss = float(c.get("ss", 0))
        if d is None: raise SystemExit("cannot read b-roll clip " + c["src"])
        if ss > d - 0.5:
            nss = max(0.0, d - seg - 0.05); print(f"warning: start {ss:.1f}s is past the end of {os.path.basename(c['src'])} ({d:.1f}s); using {nss:.1f}s"); ss = nss
        avail = max(0.2, d - ss - 0.1)
        if avail < seg: print(f"warning: {os.path.basename(c['src'])} has only {avail:.1f}s from {ss:.1f}s for a {seg:.1f}s share; it loops")
        spans.append((ss, avail))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    VIG = (1 - S["vignette"] * (((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2) * 2.0)[..., None] * S["bg_dark"]
    def grade(f):
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)[..., None].astype(np.float32); x = f.astype(np.float32)
        x = g + (x - g) * S["bg_sat"]; return np.clip(x * VIG, 0, 255).astype(np.uint8)
    readers = {}; last = {}
    def bg(t):
        k = min(int(t / seg), len(clips) - 1); c = clips[k]; lt = t - k * seg; ss, avail = spans[k]
        loop, ct = int(lt // avail), lt % avail
        if PREVIEW:
            try: f = fx.grab(P(c["src"]), ss + ct, W // 2, H // 2)
            except ValueError: f = None   # empty read: fall back below
        else:
            if (k, loop) not in readers:   # a new clip, or the clip loops: restart its reader at ss
                for r in readers.values(): r.close()
                readers.clear(); readers[(k, loop)] = Reader(P(c["src"]), ss, W // 2, H // 2)
            f = readers[(k, loop)].next()
        if f is None: f = last.get("f", np.zeros((H // 2, W // 2, 3), np.uint8))   # previous good frame
        else: last["f"] = f
        f = cv2.resize(f, (W, H), interpolation=cv2.INTER_LINEAR)
        return grade(fx.zoom(f, 1 + S["bg_push"] * lt / seg))
    for k in range(1, len(clips)): SFX.append(("whoosh", k * seg - 0.15))

    # typed title
    ti = S["title"]; lines, size = fit_lines(plan.get("title", ""), "mono", ti["max_size"], ti["min_size"], ti["max_width"], 3, ti["prompt"])
    fm = F("mono", size); total = sum(len(l) for l in lines); lh = int(size * ti["line_gap"]); cache = {}
    def title_layer(n, cur):
        key = (n, cur)
        if key not in cache:
            im = Image.new("RGBA", (W, lh * len(lines) + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im); left = n; cx, cy = ti["x"], 0
            for i, ln in enumerate(lines):
                vis = ln[:max(0, left)]; left -= len(ln); y = i * lh; x = ti["x"]
                if i == 0 and ti["prompt"]:
                    pp = vis[:len(ti["prompt"])]; d.text((x + 3, y + 3), pp, font=fm, fill=(0, 0, 0, 150)); d.text((x, y), pp, font=fm, fill=accent + (255,))
                    x += fm.getlength(pp); vis = vis[len(pp):]
                d.text((x + 3, y + 3), vis, font=fm, fill=(0, 0, 0, 150)); d.text((x, y), vis, font=fm, fill=(255, 255, 255, 255))
                if vis or i == 0 or left + len(ln) > 0: cx, cy = x + fm.getlength(vis), y
                if left <= 0: break
            if cur:
                cw = fm.getlength("M"); bb = fm.getbbox("M"); d.rectangle([cx + 4, cy + bb[1] - size * 0.08, cx + 4 + cw * 0.62, cy + bb[3] + size * 0.08], fill=accent + (255,))
            cache[key] = pil_to(im)
        return cache[key]
    t_done = ti["at"] + total / ti["cps"]
    for k in range(0, total, 2): SFX.append(("type", ti["at"] + k / ti["cps"]))

    # terminal / screen card
    cd = S["card"]; cw_, ch_, bar = cd["w"], cd["h"], cd["bar"]; bh = ch_ - bar
    ov = Image.new("RGBA", (cw_, ch_), (0, 0, 0, 0)); g = ImageDraw.Draw(ov)
    g.rounded_rectangle([0, 0, cw_ - 1, bar + cd["radius"]], cd["radius"], fill=C["term_chrome"] + (255,)); g.rectangle([0, cd["radius"], cw_ - 1, bar], fill=C["term_chrome"] + (255,))
    for k, col in enumerate(C["dots"]): x = 32 + 28 * k; g.ellipse([x - 8, bar / 2 - 8, x + 8, bar / 2 + 8], fill=col + (255,))
    fa = F("mono_reg", 24); addr = plan.get("address", "")
    if addr: bb = fa.getbbox(addr); g.text((cw_ / 2 - fa.getlength(addr) / 2, bar / 2 - (bb[3] + bb[1]) / 2), addr, font=fa, fill=C["term_text"] + (255,))
    g.rounded_rectangle([0, 0, cw_ - 1, ch_ - 1], cd["radius"], outline=(255, 255, 255, 60), width=2)
    cov_b, cov_a = pil_to(ov); card_a = rmask(cw_, ch_, cd["radius"])
    scr = P(plan["screen"]); is_img = scr.lower().endswith(IMG_EXT); svid = None
    FIT = plan.get("screen_fit", cd.get("screen_fit", "fit")); FILL = tuple(cd.get("fill", [24, 25, 30]))[::-1]
    fill_hex = "0x%02x%02x%02x" % FILL[::-1]
    if is_img:
        s = load_img(scr, "screen image"); hh = int(round(s.shape[0] * cw_ / s.shape[1]))
        page = cv2.resize(s, (cw_, hh), interpolation=cv2.INTER_AREA)   # width-fit, aspect kept
        if hh < bh:
            if FIT == "cover": page = fx.cover(s, cw_, bh)
            else:   # letterbox: centre it vertically on a dark fill
                lb = np.empty((bh, cw_, 3), np.uint8); lb[:] = FILL; y0 = (bh - hh) // 2; lb[y0:y0 + hh] = page; page = lb
    if FIT == "cover": vf = f"scale={cw_}:{bh}:force_original_aspect_ratio=increase,crop={cw_}:{bh}"
    else: vf = f"scale={cw_}:{bh}:force_original_aspect_ratio=decrease,pad={cw_}:{bh}:(ow-iw)/2:(oh-ih)/2:color={fill_hex}"
    def vid_frame(t):   # one frame of the recording (preview), aspect kept with "fit"
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", scr, "-frames:v", "1", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
        return np.frombuffer(raw, np.uint8).reshape(bh, cw_, 3) if len(raw) == bh * cw_ * 3 else np.full((bh, cw_, 3), FILL, np.uint8)
    t_in = max(cd["in_at"], min(t_done + 0.2, DUR * 0.4)); SFX.append(("whoosh", t_in - 0.1))
    vlast = {}
    def screen_at(t):
        nonlocal svid
        if is_img:
            sy = int(min(max(0, t - t_in - cd["in_s"]) * cd["scroll_px_s"], page.shape[0] - bh)); return page[sy:sy + bh]
        if PREVIEW: return vid_frame(max(0, t - t_in))
        if svid is None:
            svid = subprocess.Popen(["ffmpeg", "-v", "error", "-i", scr, "-vf", f"fps={FPS}," + vf, "-an", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        b = svid.stdout.read(cw_ * bh * 3)
        if len(b) == cw_ * bh * 3: vlast["f"] = np.frombuffer(b, np.uint8).reshape(bh, cw_, 3)   # holds the last frame at the end
        return vlast.get("f", np.full((bh, cw_, 3), FILL, np.uint8))
    cap = None
    if plan.get("pills"):
        cc = S["caption"]; txt, sz = pill_fit(plan["pills"][0], cc["size"], cc.get("min_size", 26), cc.get("max_w", 960), cc["pad_x"], True)
        im = pill(txt, sz, C["pill_bg"], C["pill_text"], cc["pad_x"], cc["h"], dot=ACCENT_DOT)
        cap = pil_to(im) + (W / 2 - im.width / 2, cc["y"] - cc["h"] / 2, t_in + cc["at_after_card"]); SFX.append(("pop", cap[4]))
    sh = S["shadow"]; f_ = cd["focal"]
    src_pts = np.float32([[0, 0], [cw_, 0], [cw_, ch_], [0, ch_]])
    corners = np.array([[-cw_ / 2, -ch_ / 2, 0], [cw_ / 2, -ch_ / 2, 0], [cw_ / 2, ch_ / 2, 0], [-cw_ / 2, ch_ / 2, 0]])

    def frame(t):
        img = bg(t)
        p = fx.ease_out((t - t_in) / cd["in_s"])
        if p > 0:
            content = screen_at(t)   # a recording is read one frame per call, so it stays in step
            tile = np.empty((ch_, cw_, 3), np.uint8); tile[bar:bar + len(content)] = content; tile[:bar] = cov_b[:bar]
            tile = cv2.blendLinear(cov_b, tile, cov_a, np.float32(1) - cov_a)
            q = fx.ease_io((t - t_in) / cd["settle_s"]); rot = [a + (b - a) * q for a, b in zip(cd["rot_from"], cd["rot_to"])]
            R = rot3(*rot); pts = corners @ R.T * (0.86 + 0.14 * p)
            cx, cy = cd["cx"] + (1 - p) * 650, cd["cy"] + (1 - p) * 420
            dst = np.float32([[cx + f_ * x / (f_ + z), cy + f_ * y / (f_ + z)] for x, y, z in pts])
            x0, y0 = np.floor(dst.min(0)).astype(int); x1, y1 = np.ceil(dst.max(0)).astype(int)
            Mx = cv2.getPerspectiveTransform(src_pts, dst - np.float32([x0, y0])); size_ = (x1 - x0, y1 - y0)
            wb = cv2.warpPerspective(tile, Mx, size_, flags=cv2.INTER_LINEAR); wa = cv2.warpPerspective(card_a, Mx, size_, flags=cv2.INTER_LINEAR)
            sa, pad = shadow_of(wa, sh["blur"]); over(img, 0, sa, x0 - pad + sh["dx"], y0 - pad + sh["dy"], sh["alpha"] * p)
            over(img, wb, wa, x0, y0, min(1, p * 1.6))
        n = int(max(0, t - ti["at"]) * ti["cps"]); cur = n < total or (t * ti["blink_hz"] * 2) % 2 < 1
        if t >= ti["at"] - 0.2:
            b, a = title_layer(min(n, total), cur); over(img, b, a, 0, ti["y"])
        if cap:
            q = fx.clamp01((t - cap[4]) / 0.35)
            if q > 0: bb, aa = zoom_scale(cap[0], cap[1], 0.6 + 0.4 * fx.back_out(q)); over(img, bb, aa, cap[2] + (cap[1].shape[1] - aa.shape[1]) / 2, cap[3] + (cap[1].shape[0] - aa.shape[0]) / 2, min(1, q * 2))
        fo = fx.clamp01((t - (DUR - S["fade_out"])) / S["fade_out"])
        return (img * (1 - fo)).astype(np.uint8) if fo > 0 else img
    def close():
        for r in readers.values(): r.close()
        if svid: svid.kill()
    frame.close = close
    return frame, [0.8, t_done * 0.6, t_in + 0.25, t_in + 0.9, (t_in + DUR) / 2, DUR - 0.8]

if MODE == "site":
    frame, shots = build_site()
elif MODE == "launch": frame, shots = build_launch()
else: raise SystemExit("mode must be 'site' or 'launch'")

if PREVIEW:
    shots = sorted({round(min(max(0.0, s), DUR - 1 / FPS), 1) for s in shots})   # monotonic, no duplicates
    if len(shots) > 8: shots = [shots[int(i * (len(shots) - 1) / 7 + 0.5)] for i in range(8)]
    fx.sheet([frame(s) for s in shots], os.path.join(OUTD, "preview_sheet.jpg"), 4, [f"{s:.1f}s" for s in shots]); print("preview written"); sys.exit()

out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"]))   # never overwrite: next free _vN
tmp = os.path.join(OUTD, "_video_device.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for i in range(N):
    enc.write(frame(i / FPS))
    if i % 60 == 0: print(f"frame {i}/{N}", flush=True)
enc.close()
if hasattr(frame, "close"): frame.close()

mix = fx.Mix(DUR)
if music: mix.music(P(music["path"]), music.get("start", 0), music.get("db", 0), 0.3, 1.0)
for name, t in SFX:
    if t < DUR - 0.3: mix.add(fx.load_audio(P(st["sfx"]["click" if name == "type" else name])), t, st["sfx_db"][name])
mix.mux(tmp, out, st["lufs"]); print("wrote", out)
