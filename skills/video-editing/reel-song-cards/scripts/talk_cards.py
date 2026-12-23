"""Song cards look (9:16) on an already-cut talking-head take + its voice.

  Moody warm lamp-lit grade; a fixed title on top; square cover cards (generated gradient + shape + typed title, or the
  user's image) with a song name + artist line pop in beside (or above) the head on spoken words, stacking into a pile
  or replacing each other; small soft word-timed captions at the bottom.

Usage: python scripts/talk_cards.py PLAN.json [--preview]   (renders go to out/ beside the plan, or $REEL_OUT)
PLAN: {"look": "songs", "video", "voice", "seconds", "face": {"cx","cy","h"}, "title", "mode": "stack"|"replace",
       "tag": "", "position": "side"|"above", "accent": [caption words],
       "cards": [{"at": "word", "nth": 1, "song": "Song name", "artist": "Artist", "cover": optional image,
                  "dur": optional seconds}], "music": {"path","start","db"}, "style": optional style file, "out"}"""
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
LOOK = plan.get("look", "songs")
if LOOK != "songs": raise SystemExit('this skill renders the "songs" look only (plan "look": "' + str(LOOK) + '")')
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

# ================================================================ SONG CARDS
def run_songs():
    S = st["songs"]; G, T, K, CA = S["grade"], S["title"], S["card"], S["caption"]
    voice = P(plan["voice"]); DUR = float(plan.get("seconds") or fx.duration(voice)); N = int(DUR * FPS)
    words = [w for w in fx.transcribe(voice, os.path.join(OUTD, "words.json")) if w["t0"] < DUR]; order = [fx.norm(w["w"]) for w in words]
    face = plan.get("face", {}); fcx, fcy, fh = face.get("cx", 0.5) * W, face.get("cy", 0.42) * H, face.get("h", 0.3) * H
    mode = plan.get("mode", "stack")
    if mode not in ("stack", "replace"): raise SystemExit('songs "mode" must be "stack" or "replace"')

    # ---- grade (precomputed LUT + vignette + lamp glow)
    x = np.arange(256, dtype=np.float32) / 255
    base = (x ** G["gamma"]) * G["darken"]
    LUT = [np.clip(base * 255 * G["warm"][c] + G["lift"][c] * (1 - x), 0, 255).astype(np.uint8) for c in range(3)]   # R,G,B
    LUT_BGR = np.stack([LUT[2], LUT[1], LUT[0]], -1)[:, None, :].reshape(256, 1, 3)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - fcx) / W) ** 2 + ((yy - fcy) / W) ** 2)
    VIG = (1 - G["vignette"] * np.clip((d - G["vig_r0"]) / (G["vig_r1"] - G["vig_r0"]), 0, 1) ** 1.5)[..., None]
    ld = np.sqrt(((xx - G["lamp"][0] * W) / W) ** 2 + ((yy - G["lamp"][1] * H) / W) ** 2)
    LAMP = (np.clip(1 - ld / G["lamp_r"], 0, 1) ** 2)[..., None] * np.array(G["lamp_color"][::-1], np.float32) * G["lamp_alpha"]
    tdim = np.clip(1 - np.arange(H, dtype=np.float32) / T["dim_reach"], 0, 1)[:, None, None] ** 1.4 * T["top_dim"]
    VIG3 = np.repeat(VIG * (1 - tdim), 3, 2).astype(np.float32); LAMP8 = np.clip(LAMP, 0, 255).astype(np.uint8)
    def grade(f):      # uint8 cv2 ops (multi-threaded): warm curves -> desaturate -> vignette/top dim -> lamp glow
        g = cv2.LUT(f, LUT_BGR)
        if G["desat"] > 0: g = cv2.addWeighted(g, 1 - G["desat"], cv2.cvtColor(cv2.cvtColor(g, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR), G["desat"], 0)
        return cv2.add(cv2.multiply(g, VIG3, dtype=cv2.CV_8U), LAMP8)

    TITLE, _, title_bot = title_layer(plan.get("title", ""), "title", T["size"], T["max_lines"], T["max_w"], T["y"], C["white"], C["cream"])
    tb = TITLE.getbbox()
    if tb:
        TA = np.asarray(TITLE.crop(tb)); T_A = TA[..., 3:4].astype(np.float32) / 255; T_RGB = TA[..., :3][..., ::-1].astype(np.float32) * T_A
    def put_title(img):
        if not tb: return img
        x0, y0, x1, y1 = tb; img[y0:y1, x0:x1] = (img[y0:y1, x0:x1] * (1 - T_A) + T_RGB).astype(np.uint8); return img

    # ---- cards: anchor, cover, render
    def anchor(e):
        n = fx.norm(e["at"]); hits = [k for k, x in enumerate(order) if x == n]; nth = int(e.get("nth", 1))
        if len(hits) < nth: raise SystemExit(f'"{e["at"]}" is said {len(hits)} time(s) in the voice, not {nth}. Spoken: ' + " ".join(w["w"] for w in words[:80]))
        return hits[nth - 1]

    def gen_cover(song, artist, side):
        hsh = int(hashlib.md5((song + "|" + artist).encode("utf-8")).hexdigest(), 16)
        pal = st["cover_palettes"][hsh % len(st["cover_palettes"])]; shape = (hsh >> 8) % 5; flip = (hsh >> 16) % 2
        a, b = np.array(pal[0], np.float32), np.array(pal[1], np.float32)
        yy2, xx2 = np.mgrid[0:side, 0:side].astype(np.float32) / side
        tt = np.clip((yy2 * 0.75 + (xx2 if flip else 1 - xx2) * 0.25), 0, 1)[..., None]
        im = Image.fromarray((a * (1 - tt) + b * tt).astype(np.uint8), "RGB").convert("RGBA")
        lay = Image.new("RGBA", (side, side), (0, 0, 0, 0)); dd = ImageDraw.Draw(lay); s = side
        light = tuple(int(min(255, v * 0.5 + 140)) for v in pal[0]); dark = tuple(int(v * 0.6) for v in pal[1])
        if shape == 0:      # sunset disc with stripe cut-outs
            r = s * 0.27; cx0, cy0 = s * (0.62 if flip else 0.38), s * 0.40
            dd.ellipse([cx0 - r, cy0 - r, cx0 + r, cy0 + r], fill=light + (235,))
            for k in range(4): yk = cy0 + r * (0.1 + 0.22 * k); dd.rectangle([0, yk, s, yk + 4 + 3 * k], fill=(0, 0, 0, 0))
            m = Image.new("L", (s, s), 0); ImageDraw.Draw(m).ellipse([cx0 - r, cy0 - r, cx0 + r, cy0 + r], fill=255)
            for k in range(4): yk = cy0 + r * (0.1 + 0.22 * k); ImageDraw.Draw(m).rectangle([0, yk, s, yk + 4 + 3 * k], fill=0)
            lay = Image.new("RGBA", (s, s), light + (0,)); lay.putalpha(m.point(lambda v: v * 235 // 255))
        elif shape == 1:    # concentric rings
            cx0, cy0 = s * (0.7 if flip else 0.3), s * 0.36
            for k in range(7): r = s * (0.06 + 0.075 * k); dd.ellipse([cx0 - r, cy0 - r, cx0 + r, cy0 + r], outline=light + (200 - 22 * k,), width=max(2, s // 90))
        elif shape == 2:    # wave lines
            for k in range(9):
                pts = [(xk, s * (0.12 + 0.065 * k) + math.sin(xk / s * 6.3 + k * 0.6 + flip) * s * 0.03) for xk in range(0, s + 8, 8)]
                dd.line(pts, fill=light + (210 - 15 * k,), width=max(2, s // 110))
        elif shape == 3:    # dot grid fading
            n = 8
            for i in range(n):
                for j in range(n - 3):
                    rr = s * 0.018 * (1 - j / (n - 1) * 0.6); px, py = s * (0.1 + 0.8 * i / (n - 1)), s * (0.1 + 0.5 * j / (n - 4))
                    dd.ellipse([px - rr, py - rr, px + rr, py + rr], fill=light + (220,))
        else:               # soft blobs
            for k, (u, v, rr) in enumerate(((0.3, 0.3, 0.26), (0.68, 0.22, 0.18), (0.55, 0.5, 0.22))):
                dd.ellipse([s * (u - rr), s * (v - rr), s * (u + rr), s * (v + rr)], fill=(light if k != 1 else dark) + (190,))
            lay = lay.filter(ImageFilter.GaussianBlur(s * 0.04))
        im.alpha_composite(lay)
        # bottom shade + typed title on the cover (lowercase serif, 2 lines max)
        shade = np.clip((np.arange(s, dtype=np.float32) / s - 0.45) / 0.55, 0, 1) ** 1.3 * 170
        sh = Image.new("RGBA", (s, s), (0, 0, 0, 0)); sh.putalpha(Image.fromarray(np.repeat(shade[:, None], s, 1).astype(np.uint8))); im.alpha_composite(sh)
        size, smin = int(s * 0.15), int(s * 0.09)
        while True:
            fc = F("cover", size); ls = wrap_words(song.lower(), fc, s * 0.84)
            if (len(ls) <= 2 and all(fc.getlength(l) <= s * 0.84 for l in ls)) or size <= smin: break
            size -= 2
        if len(ls) > 2: ls = [ls[0], " ".join(ls[1:])]      # too long even at the minimum size: the 2nd line ends in "..."
        dd = ImageDraw.Draw(im); y = s * 0.92 - size * 1.08 * len(ls)
        for l in ls: dd.text((s * 0.08, y), ellipsize(l, fc, s * 0.84), font=fc, fill=(255, 250, 240, 255)); y += size * 1.08
        return im

    def user_cover(path, side):
        im = Image.open(P(path)); im.load(); im = im.convert("RGBA"); s = min(im.size)
        im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width - s) // 2 + s, (im.height - s) // 2 + s))
        bg = Image.new("RGBA", im.size, (20, 20, 20, 255)); bg.alpha_composite(im)
        return bg.resize((side, side), Image.LANCZOS)

    tag = (plan.get("tag") or "").strip()
    def card_img(c):
        cw, pad = K["w"], K["pad"]; side = cw - 2 * pad
        cov = user_cover(c["cover"], side) if c.get("cover") else gen_cover(c["song"], c.get("artist", ""), side)
        if tag:
            ft = F("tag", 20); tw = ft.getlength(tag.upper()) + 22; dt = ImageDraw.Draw(cov)
            dt.rounded_rectangle([10, 10, 10 + tw, 40], 15, fill=(0, 0, 0, 150)); dt.text((21, 25), tag.upper(), font=ft, fill=(255, 255, 255, 235), anchor="lm")
        cm = rounded_mask(side, side, K["cover_r"]); cov.putalpha(Image.fromarray(np.minimum(np.asarray(cov.getchannel("A")), np.asarray(cm))))
        f1, f2 = F("card_title", K["title_size"]), F("card_artist", K["artist_size"])
        eqw = K["eq_bars"] * (K["eq_w"] + 4) + 12
        ts = K["title_size"]
        while f1.getlength(c["song"]) > side and ts > K["title_min"]: ts -= 1; f1 = F("card_title", ts)
        t1 = ellipsize(c["song"], f1, side); t2 = ellipsize(c.get("artist", ""), f2, side - eqw)
        ch = pad + side + K["gap"] + int(K["title_size"] * 1.2) + (int(K["artist_size"] * 1.25) if t2 else 0) + pad
        m = 40; im = Image.new("RGBA", (cw + 2 * m, ch + 2 * m), (0, 0, 0, 0))
        shm = Image.new("L", im.size, 0); ImageDraw.Draw(shm).rounded_rectangle([m + K["shadow_off"][0], m + K["shadow_off"][1], m + cw + K["shadow_off"][0], m + ch + K["shadow_off"][1]], K["r"], fill=K["shadow_alpha"])
        shl = Image.new("RGBA", im.size, (0, 0, 0, 0)); shl.putalpha(shm.filter(ImageFilter.GaussianBlur(K["shadow_blur"]))); im.alpha_composite(shl)
        d = ImageDraw.Draw(im); d.rounded_rectangle([m, m, m + cw, m + ch], K["r"], fill=C["card"] + (238,), outline=C["card_line"] + (255,), width=2)
        im.alpha_composite(cov, (m + pad, m + pad)); y = m + pad + side + K["gap"]
        d.text((m + pad, y), t1, font=f1, fill=C["white"] + (255,))
        if t2: d.text((m + pad, y + int(K["title_size"] * 1.2)), t2, font=f2, fill=C["artist"] + (255,))
        ay = y + int(K["title_size"] * 1.2) if t2 else y
        eq = (m + cw - pad - eqw + 12, ay + 4)   # where the equalizer bars go (drawn live, right of the artist line)
        return im, eq, ch

    cards = []
    for e in plan.get("cards", []):
        if not (e.get("song") or "").strip(): print(f'warning: a card on "{e.get("at")}" has no song name; skipped'); continue
        ai = anchor(e); im, eq, ch = card_img(e)
        cards.append({"t0": max(0.0, words[ai]["t0"] - 0.03), "im": im, "eq": eq, "h": ch, "e": e})
    cards.sort(key=lambda c: c["t0"])
    for k, c in enumerate(cards):
        if k and c["t0"] - cards[k - 1]["t0"] < 0.3: print(f'note: the card "{c["e"]["song"]}" lands within 0.3 s of the previous one')
        end = DUR
        if c["e"].get("dur"): end = min(DUR, c["t0"] + float(c["e"]["dur"]))
        if mode == "replace" and k + 1 < len(cards): end = min(end, cards[k + 1]["t0"] + K["exit"])
        c["t1"] = end; c["stay"] = end >= DUR - 0.05; c["rot"] = K["rest_rot"] * (1 if k % 2 == 0 else -1)
    # stack mode: a card fades back as newer cards land; past max_visible it leaves
    def depth(k, t):
        if mode != "stack": return 0.0
        return sum(fx.ease_out((t - n["t0"]) / K["depth_t"]) for n in cards[k + 1:] if t >= n["t0"])
    right = fcx / W < 0.5; side_sign = 1 if right else -1
    pos = plan.get("position") or S["position"]
    ch_max = max([c["h"] for c in cards] or [400])
    SC = 1.0
    if pos == "above":   # shrink the cards to the band between the title and the forehead; too small -> fall back to side
        pile = abs(K["depth_dy"]) * ((K["max_visible"] - 1) if mode == "stack" and len(cards) > 1 else 0)
        top, bot = title_bot + 30, fcy - K["above_gap"] * fh; SC = min(1.0, (bot - top - pile) / ch_max)
        if SC < K["above_min_scale"]:
            print(f"warning: only {int(bot - top)} px between the title and the head - too little for cards above the head; using side instead"); pos = "side"; SC = 1.0
        else: CX = W / 2; CY = top + pile + ch_max * SC / 2
    if pos != "above":
        CX = W - K["x_margin"] - K["w"] / 2 if right else K["x_margin"] + K["w"] / 2
        CY = min(max(fcy + K["y"] * H, title_bot + 40 + ch_max / 2 + abs(K["depth_dy"]) * (K["max_visible"] - 1)), S["caption"]["y"] - 70 - ch_max / 2)
    print("cards:", [(c["e"]["song"], round(float(c["t0"]), 2), round(float(c["t1"]), 2)) for c in cards], "at", (int(CX), int(CY)), mode, pos, f"scale {SC:.2f}")

    groups = caption_groups(words, dict(CA, font="cap"))

    def frame_at(i, f):
        t = i / FPS; img = grade(f)
        img = put_title(img); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for k, c in enumerate(cards):
            if t < c["t0"] or (t >= c["t1"] and not c["stay"]): continue
            lt = t - c["t0"]; dp = depth(k, t)
            if dp >= K["max_visible"]: continue
            a = fx.clamp01(lt / 0.08) * (1 - fx.clamp01(dp - (K["max_visible"] - 1)))
            p = fx.clamp01(lt / K["pop"]); sc = K["from_scale"] + (1 - K["from_scale"]) * fx.back_out(p, 2.0)
            rot = c["rot"] + side_sign * K["enter_rot"] * (1 - fx.ease_out(p))
            x, y = CX + side_sign * K["depth_dx"] * dp * SC, CY + K["depth_dy"] * dp * SC; sc *= (1 - K["depth_scale"] * dp) * SC
            if not c["stay"] and t > c["t1"] - K["exit"]:      # leave: fly out sideways (replace) or shrink (dur)
                q = fx.ease_io((t - (c["t1"] - K["exit"])) / K["exit"])
                if mode == "replace": x += side_sign * K["fly"] * q; rot += side_sign * 12 * q
                else: sc *= 1 - 0.6 * q
                a *= 1 - q
            im = c["im"]
            newest = not any(n["t0"] <= t for n in cards[k + 1:])
            if dp > 0.01 or newest:
                im = im.copy()
                if newest:      # live equalizer on the card on top
                    dq = ImageDraw.Draw(im); ex, ey = c["eq"]
                    for b in range(K["eq_bars"]):
                        hb = K["eq_h"] * (0.3 + 0.7 * abs(math.sin(t * (5.1 + 1.7 * b) + b * 1.3)))
                        dq.rounded_rectangle([ex + b * (K["eq_w"] + 4), ey + K["eq_h"] - hb, ex + b * (K["eq_w"] + 4) + K["eq_w"], ey + K["eq_h"]], 2, fill=C["amber"] + (255,))
                if dp > 0.01:
                    dk = Image.new("RGBA", im.size, (0, 0, 0, 0)); dk.putalpha(im.getchannel("A").point(lambda v: int(v * min(0.8, K["depth_dark"] * dp))))
                    im.alpha_composite(dk)
            fx.paste(lay, im, x, y, sc, rot, a)
        draw_caption(lay, groups, t, CA, "cap", C["white"], C["cream"], alpha=CA["alpha"])
        return finish(img, lay, CA["y"] - 90)

    SRC = fx.Stream(P(plan["video"]), W, H, FPS)
    if PREVIEW:
        want = sorted({round(min(c["t0"] + 0.55, DUR - 0.05), 2) for c in cards} | {round(min(c["t0"] + 0.12, DUR - 0.05), 2) for c in cards[:1]} | {round(DUR - 0.1, 2)})
        if len(want) > 8: want = [want[int(k * (len(want) - 1) / 7)] for k in range(8)]
        shots = []
        for i in range(N):
            f = SRC.next()
            if any(abs(i / FPS - x) < 0.5 / FPS for x in want): shots.append(frame_at(i, f))
            if i / FPS > want[-1] + 0.1: break
        SRC.close(); fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 4, [f"{x:.1f}s" for x in want]); print("preview", len(shots), "frames"); return
    tmp = os.path.join(OUTD, "_video_cards.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
    for i in range(N): enc.write(frame_at(i, SRC.next()))
    enc.close(); SRC.close()
    mix = fx.Mix(DUR); mix.add(fx.load_audio(voice, 0, DUR), 0, -1)
    if plan.get("music"):
        m = plan["music"]; mix.music(P(m["path"]), float(m.get("start", 0)), float(m.get("db", -22)))
    for k, c in enumerate(cards):
        sfx(mix, "card", c["t0"], DUR)
        if mode == "replace" and k: sfx(mix, "card_out", c["t0"] - 0.05, DUR)
    _o = fx.free_path(OUT); mix.mux(tmp, _o, st["lufs"]); print("wrote", _o)

run_songs()
