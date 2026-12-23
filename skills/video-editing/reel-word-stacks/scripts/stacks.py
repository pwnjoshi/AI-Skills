"""Bold word stacks (9:16) on an already-cut talking-head take + its voice.

On spoken words a STACK of 1-4 huge heavy caps lines appears in the upper part of the frame (above / around the head):
each line a different palette colour (red, royal blue, white, yellow), tight leading, slid in alternately from the left and
right with a slight tilt; later lines land when their own word is spoken (if it is said soon after the anchor), else on a
short stagger. A number line ("$2,000", "2026", "50%", or any line starting with "#") slams in with a radial zoom blur +
flash; a line ending " x" gets a red X strike; an optional icon PNG pops beside the head. Light punch zoom per stack,
small word-timed captions at the bottom.

Usage: python scripts/stacks.py PLAN.json [--preview]   (renders go to out/ beside the plan, or $REEL_OUT)
PLAN: {"video", "voice", "seconds", "face": {"cx","cy","h"}, "accent": [words],
       "stacks": [{"at": "most", "nth": 1, "lines": ["MOST PEOPLE", "PAY", "$2,000"], "dur": optional, "offset": optional}],
       "icons": [{"at": "pass", "nth": 1, "src": "icon.png", "dur": optional}], "music": {"path","start","db"}, "out"}"""
import json, os, re, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
HERE = fx.SKILL_ROOT
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # non-ASCII stack text must not crash a cp1252 console
except Exception: pass

plan = json.load(open(sys.argv[1], encoding="utf-8")); PREVIEW = "--preview" in sys.argv
st = json.load(open(os.path.join(HERE, "style.json"), encoding="utf-8"))
OUTD = os.path.dirname(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); os.makedirs(OUTD, exist_ok=True)
W, H, FPS = 1080, 1920, 30
F = fx.Fonts(st["fonts"]); C = {k: tuple(v) for k, v in st["colors"].items()}
P = fx.resolver(sys.argv[1])
voice = P(plan["voice"]); DUR = float(plan.get("seconds") or fx.duration(voice)); N = int(DUR * FPS)
words = fx.transcribe(voice, os.path.join(OUTD, "words.json")); order = [fx.norm(w["w"]) for w in words]
accent = {fx.norm(w) for w in plan.get("accent", [])}
face = plan.get("face", {}); fcx, fcy, fh = face.get("cx", 0.5) * W, face.get("cy", 0.42) * H, face.get("h", 0.3) * H
S, NU, SK, IC, PU, CA = st["stack"], st["number"], st["strike"], st["icon"], st["punch"], st["caption"]

def anchor(e):
    n = fx.norm(e["at"]); hits = [k for k, x in enumerate(order) if x == n]; nth = int(e.get("nth", 1))
    if len(hits) < nth: raise SystemExit(f'"{e["at"]}" is said {len(hits)} time(s) in the voice, not {nth}. Spoken: ' + " ".join(w["w"] for w in words[:80]))
    return hits[nth - 1]

# ---------------------------------------------------------------- text helpers
NOTDEF = {}
def drawable(text, kind="stack"):
    """drop characters the font has no glyph for (they would draw as blank boxes); returns (clean, dropped)"""
    f = F(kind, 100)
    if kind not in NOTDEF: nd = f.getmask("\ue000"); NOTDEF[kind] = (nd.size, bytes(nd))
    keep, drop = [], []
    for ch in text:
        if not ch.isspace():
            m = f.getmask(ch)
            if (m.size, bytes(m)) == NOTDEF[kind]: drop.append(ch); continue
        keep.append(ch)
    return re.sub(r"\s+", " ", "".join(keep)).strip(), drop

NUM_TOK = re.compile(r"^[$€£₹]?\d[\d,.]*[%KMB+]?$")
def auto_num(s):
    """slam only on real numbers: currency, percent, thousands separators or >= number.auto_digits digits (not WEB3 / TOP 10)"""
    for tok in s.split():
        if NUM_TOK.match(tok) and (tok[0] in "$€£₹" or "%" in tok or "," in tok or sum(c.isdigit() for c in tok) >= NU["auto_digits"]): return True
    return False

def fit(text, base):
    bb = F("stack", base).getbbox(text); return int(min(base, base * S["max_w"] / max(1, bb[2] - bb[0])))

def wrap(text, base):
    """split a line at the space nearest its middle while it would be smaller than stack.min_size at full width"""
    if fit(text, base) >= S["min_size"] or " " not in text: return [text]
    sp = [m.start() for m in re.finditer(" ", text)]; c = min(sp, key=lambda k: abs(k - len(text) / 2))
    return wrap(text[:c].strip(), base) + wrap(text[c + 1:].strip(), base)

def darker(c, k=0.42): return tuple(int(v * k) for v in c)
def line_img(text, size, col, depth):
    """heavy caps with dark stroke, block extrusion down-right and a soft drop shadow; image centre = ink centre"""
    f = F("stack", size); bb = f.getbbox(text); tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad = S["shadow_px"] * 2 + depth + S["stroke"] + 10; w, h = tw + 2 * pad, th + 2 * pad
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).text((pad - bb[0], pad - bb[1]), text, font=f, fill=255, stroke_width=S["stroke"], stroke_fill=255)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sh = Image.new("RGBA", (w, h), C["shadow"] + (0,)); sm = Image.new("L", (w, h), 0); sm.paste(m, (int(depth * 0.6) + 6, depth + 10))
    sh.putalpha(sm.filter(ImageFilter.GaussianBlur(S["shadow_px"])).point(lambda v: v * S["shadow_alpha"] // 255)); im.alpha_composite(sh)
    side = C["gold_side"] if col == C["yellow"] else darker(col) if col != C["white"] else (120, 124, 140)
    ext = np.zeros((h, w), np.uint8); ma = np.asarray(m)
    for k in range(1, depth + 1):   # union of the glyph mask shifted down-right = solid extruded block
        dx = int(k * 0.6); ext[k:, dx:] = np.maximum(ext[k:, dx:], ma[:h - k, :w - dx])
    sl = Image.new("RGBA", (w, h), side + (0,)); sl.putalpha(Image.fromarray(ext)); im.alpha_composite(sl)
    d = ImageDraw.Draw(im); d.text((pad - bb[0], pad - bb[1]), text, font=f, fill=col + (255,), stroke_width=S["stroke"], stroke_fill=C["shadow"] + (255,))
    return im, tw, th

# ---------------------------------------------------------------- stacks: parse, timing
stacks = []
for e in plan.get("stacks", []):
    ai = anchor(e); items = []
    for s in [x.strip() for x in e["lines"] if x.strip()][:4]:
        strike = bool(re.search(r"\s[xX]$", s)); s = re.sub(r"\s[xX]$", "", s).strip()
        force = s.startswith("#"); s = s.lstrip("#").strip().upper()
        s, dropped = drawable(s)
        if dropped: print(f"warning: the stack font has no glyph for {ascii(''.join(dropped))} in a line on \"{e['at']}\"; dropped")
        if not s: print(f"warning: an empty line in the stack on \"{e['at']}\" was skipped"); continue
        base = S["number_size"] if (force or auto_num(s)) else S["size"]; parts = wrap(s, base)
        if len(parts) > 1: print(f"note: long line {ascii(s)} wrapped into {len(parts)} lines")
        items += [(p, strike, force or auto_num(p)) for p in parts]
    if len(items) > S["max_lines"]:
        print(f"warning: the stack on \"{e['at']}\" has {len(items)} lines after wrapping; only the first {S['max_lines']} are shown"); items = items[:S["max_lines"]]
    if not items: print(f"warning: the stack on \"{e['at']}\" has no drawable lines; skipped"); continue
    lines = []; t = words[ai]["t0"] - 0.03 + e.get("offset", 0); pj = ai; ci = 0
    for k, (s, strike, num) in enumerate(items):
        if k:
            tok = fx.norm(s.split()[0]); hit = next((j for j in range(pj + 1, min(len(words), ai + S["sync_window"])) if order[j] == tok), None)
            if hit is not None: t = max(words[hit]["t0"] - 0.03, t + 0.08); pj = hit
            else: t = t + S["stagger"]
        if num: col = C["yellow"]
        else: col = C[st["palette"][ci % len(st["palette"])]]; ci += 1
        if num and k and col == lines[-1]["col"]: col = C["white"]
        lines.append({"text": s, "t": t, "num": num, "strike": strike, "col": col})
    e["lines"], e["t0"] = lines, lines[0]["t"]; stacks.append(e)
stacks.sort(key=lambda e: e["t0"])
for i, e in enumerate(stacks):
    last = e["lines"][-1]["t"]; end, why = last + S["hold"], "its hold ends"
    if e.get("dur"): end, why = e["t0"] + float(e["dur"]), "its dur ends"
    if i + 1 < len(stacks) and stacks[i + 1]["t0"] - 0.02 < end: end, why = stacks[i + 1]["t0"] - 0.02, "the next stack starts first"
    if DUR < end: end, why = DUR, "the video ends first"
    e["t1"] = end; e["stay"] = e["t1"] >= DUR - 0.05
    for L in e["lines"]:
        if L["t"] >= e["t1"]: print(f"warning: line {ascii(L['text'])} never shows ({why})")
    e["lines"] = [L for L in e["lines"] if L["t"] < e["t1"]]
    if not e["lines"]: print(f"warning: the stack on \"{e['at']}\" never shows ({why}); skipped")
stacks = [e for e in stacks if e["lines"]]

# ---------------------------------------------------------------- stacks: layout in the band above the face
TOP = S["top"]; BOT = max(fcy - S["face_gap"] * fh, TOP + S["min_band"])   # min band: a high head overlaps rather than crashing
def hgt(L): bb = F("stack", L["size"]).getbbox(L["text"]); return bb[3] - bb[1]
for e in stacks:
    for L in e["lines"]: L["size"] = fit(L["text"], S["number_size"] if L["num"] else S["size"])
    tot = sum(hgt(L) for L in e["lines"]) + S["gap"] * (len(e["lines"]) - 1)
    if tot > BOT - TOP:   # shrink to the band, but never below stack.min_size (then the bottom lines reach onto the head)
        gaps = S["gap"] * (len(e["lines"]) - 1); k = max(0.01, BOT - TOP - gaps) / (tot - gaps)   # gaps do not scale
        for L in e["lines"]: L["size"] = max(int(L["size"] * k), min(S["min_size"], L["size"]))
        tot = sum(hgt(L) for L in e["lines"]) + S["gap"] * (len(e["lines"]) - 1)
    y = y0 = TOP + max(0, (BOT - TOP - tot) / 2)
    for k, L in enumerate(e["lines"]):
        depth = S["number_extrude"] if L["num"] else S["extrude"]
        L["im"], L["w"], L["h"] = line_img(L["text"], L["size"], L["col"], depth)
        L["x"], L["y"] = W / 2, y + L["h"] / 2; y += L["h"] + S["gap"]
        L["side"] = -1 if k % 2 == 0 else 1; L["rot"] = S["rest_rot"] * (1 if k % 2 == 0 else -1)
        L["rest"] = L["im"].rotate(L["rot"], resample=Image.BICUBIC, expand=True)
    e["cy"] = (y0 + y - S["gap"]) / 2; e["bottom"] = y - S["gap"]
    if e["bottom"] > BOT + 4: print(f"note: the stack on \"{e['at']}\" is taller than the band and reaches lower onto the head (high face or many lines)")
# number slams close together: only the first keeps the full footage blur (later ones use number.repeat_blur)
prev = -9.0
for L in sorted([L for e in stacks for L in e["lines"] if L["num"]], key=lambda L: L["t"]):
    L["blur_k"] = NU["repeat_blur"] if L["t"] - prev < NU["blur"] else 1.0; prev = L["t"]
print("stacks:", [(round(e["t0"], 2), round(e["t1"], 2), [(L["text"], round(L["t"], 2), L["size"]) for L in e["lines"]]) for e in stacks])

icons = []
for e in plan.get("icons", []):
    ai = anchor(e); im = Image.open(P(e["src"])).convert("RGBA"); s = IC["w"] / max(im.width, im.height)
    im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    m = 30 + max(IC["shadow_off"]) + 2 * IC["shadow_blur"]; ox, oy = IC["shadow_off"]
    sh = Image.new("RGBA", (im.width + 2 * m, im.height + 2 * m), (0, 0, 0, 0)); a = Image.new("L", sh.size, 0); a.paste(im.getchannel("A"), (m + ox, m + oy))
    blk = Image.new("RGBA", sh.size, C["shadow"] + (0,)); blk.putalpha(a.filter(ImageFilter.GaussianBlur(IC["shadow_blur"])).point(lambda v: v * IC["shadow_alpha"] // 255))
    sh.alpha_composite(blk); sh.alpha_composite(im, (m, m))
    right = fcx / W < 0.5; half = 0.38 * fh + im.width / 2 + IC["x_gap"] * W
    x = min(W - im.width / 2 - 20, fcx + half) if right else max(im.width / 2 + 20, fcx - half)
    t0 = words[ai]["t0"] - 0.03
    icons.append({"im": sh, "t0": t0, "t1": min(DUR, t0 + float(e.get("dur") or IC["dur"])), "x": x, "y": fcy + IC["y"] * H, "rot": -IC["tilt"] if right else IC["tilt"]})

# ---------------------------------------------------------------- captions (groups fitted to caption.max_w)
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
    if not cand: return []
    num = [w for w in cand if any(ch.isdigit() for ch in w["w"])]
    return [num[0] if num else max(cand, key=lambda w: len(fx.norm(w["w"])))]
def group_at(t):
    for k, g in enumerate(groups):   # a group stays up to 0.25 s after its last word, but never past the next group's start
        nxt = groups[k + 1]["w"][0]["t0"] - 0.05 if k + 1 < len(groups) else 1e9
        if g["w"][0]["t0"] - 0.05 <= t <= min(g["w"][-1]["t1"] + 0.25, nxt): return g
CAPC = {}
def cap_img(s, key, size):
    if (s, key, size) not in CAPC:
        CAPC[(s, key, size)] = fx.text_img(s, F("cap", size), C["cap_key"] if key else C["cap"], stroke=CA["stroke"],
                                           stroke_fill=C["shadow"], shadow=(0, 0, 0), glow_px=CA["glow_px"])
    return CAPC[(s, key, size)]

# ---------------------------------------------------------------- frame
REACH = min(H, BOT + S["dim_reach"]); GR = int(REACH)
GRAD = np.clip(1 - np.arange(H, dtype=np.float32) / REACH, 0, 1)[:, None, None] ** 1.3
def radial_blur(img, k, cx, cy, n=NU["blur_samples"]):
    acc = np.zeros(img.shape, np.float32)
    for j in range(n): acc += fx.zoom(img, 1 + NU["blur_zoom"] * k * j / (n - 1), cx, cy)
    return (acc / n).astype(np.uint8)

def stack_k(e, t):   # exit scale 1 -> 0
    if e["stay"] or t < e["t1"] - S["exit"]: return 1.0
    return 1 - fx.ease_io((t - (e["t1"] - S["exit"])) / S["exit"])

def frame_at(i, f):
    t = i / FPS; img = f
    act = [e for e in stacks if e["t0"] <= t < e["t1"] or (e["stay"] and t >= e["t0"])]
    # punch zoom + number kick + radial blur/flash on the footage
    z, blur, flash, bc = 1.0, 0.0, 0.0, (W / 2, H / 2)
    for e in act:
        z += PU["zoom"] * fx.ease_out((t - e["t0"]) / PU["in"]) * stack_k(e, t)
        for L in e["lines"]:
            dt = t - L["t"]
            if L["num"] and 0 <= dt < NU["blur"]:
                z += PU["number_kick"] * (1 - dt / NU["blur"]) * max(L["blur_k"], 0.5)
                if L["blur_k"] * (1 - dt / NU["blur"]) > blur: blur = L["blur_k"] * (1 - dt / NU["blur"]); bc = (L["x"], L["y"])
                flash = max(flash, NU["flash_alpha"] * max(L["blur_k"], 0.5) * fx.clamp01(1 - dt / NU["flash"]))
    if z > 1.001: img = fx.zoom(img, z, fcx, fcy)
    if blur > 0.02: img = radial_blur(img, blur, *bc)
    vis = max([fx.clamp01((t - e["t0"]) / S["fade_in"]) * stack_k(e, t) for e in act] or [0])
    if vis > 0.01: img = img.copy(); img[:GR] = (img[:GR] * (1 - S["top_dim"] * vis * GRAD[:GR])).astype(np.uint8)
    if flash > 0.01: img = (img + (255 - img.astype(np.float32)) * flash).astype(np.uint8)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for e in act:
        k = stack_k(e, t); cx, cy = W / 2, e["cy"]
        for L in e["lines"]:
            dt = t - L["t"]
            if dt < 0: continue
            x, y = cx + (L["x"] - cx) * k, cy + (L["y"] - cy) * k
            if L["num"]:
                p = fx.clamp01(dt / NU["slam"]); sc = (NU["from_scale"] - (NU["from_scale"] - 1) * fx.ease_out(p)) * k; a = fx.clamp01(p * 4)
                if p < 1:
                    for g in range(NU["ghosts"], 0, -1): fx.paste(lay, L["im"], x, y, sc * (1 + NU["ghost_scale"] * g * (1 - p)), L["rot"], a * NU["ghost_alpha"] / g)
                    fx.paste(lay, L["im"], x, y, sc, L["rot"], a)
                else: fx.paste(lay, L["rest"], x, y, k, 0, 1)
            else:
                p = fx.clamp01(dt / S["enter"])
                if p < 1:
                    off = L["side"] * S["slide"] * (1 - fx.back_out(p, 1.2)); rot = L["rot"] + L["side"] * -S["enter_rot"] * (1 - p)
                    fx.paste(lay, L["im"], x + off * k, y, k, rot, fx.clamp01(p * 3))
                else: fx.paste(lay, L["rest"], x, y, k, 0, 1)
            if L["strike"]:
                q = fx.clamp01((dt - SK["delay"]) / SK["draw"])
                if q > 0:
                    hw, hh = L["w"] / 2 * 1.05 * k, L["h"] / 2 * 1.1 * k; lw = max(6, int(L["h"] * SK["width"] * k)); sx, sy = SK["shadow_off"]
                    for (x0, y0, x1, y1), qq in (((x - hw, y - hh, x + hw, y + hh), fx.clamp01(q * 2)), ((x + hw, y - hh, x - hw, y + hh), fx.clamp01(q * 2 - 1))):
                        if qq <= 0: continue
                        ex, ey = x0 + (x1 - x0) * qq, y0 + (y1 - y0) * qq
                        d.line([(x0 + sx, y0 + sy), (ex + sx, ey + sy)], fill=C["shadow"] + (SK["shadow_alpha"],), width=lw)
                        d.line([(x0, y0), (ex, ey)], fill=C["strike"] + (255,), width=lw)
                        for px, py in ((x0, y0), (ex, ey)): d.ellipse([px - lw / 2, py - lw / 2, px + lw / 2, py + lw / 2], fill=C["strike"] + (255,))
    for c in icons:
        if not (c["t0"] <= t < c["t1"]): continue
        lt = t - c["t0"]; p = fx.back_out(lt / IC["pop"], 2.2); out = fx.clamp01((c["t1"] - t) / IC["fade"]) if c["t1"] < DUR - 0.05 else 1
        bob = IC["bob_px"] * np.sin(lt * IC["bob_speed"])
        fx.paste(lay, c["im"], c["x"], c["y"] + bob, max(0.02, p) * out, c["rot"] * (1 - 0.6 * fx.clamp01(lt / 0.5)), fx.clamp01(lt / 0.08))
    g = group_at(t)
    if g:
        keys = keys_of(g["w"]); txt = [w["w"].strip(",.") for w in g["w"]]; fc = F("cap", g["size"]); sp = fc.getlength(" ")
        x = W / 2 - cap_w(g["w"], g["size"]) / 2
        for s, w in zip(txt, g["w"]):
            a = fx.ease_out((t - w["t0"] + 0.05) / 0.12)
            if a > 0: fx.paste(lay, cap_img(s, w in keys, g["size"]), x + fc.getlength(s) / 2, CA["y"] + 10 * (1 - a), 1, 0, a)
            x += fc.getlength(s) + sp
    bb = lay.getbbox()   # composite only the drawn area (much faster than the whole frame)
    if not bb: return img
    x0, y0, x1, y1 = bb; img = np.ascontiguousarray(img).copy()
    img[y0:y1, x0:x1] = fx.composite(img[y0:y1, x0:x1], lay.crop(bb)); return img

# ---------------------------------------------------------------- preview sheet or full render
SRC = fx.Stream(P(plan["video"]), W, H, FPS)
if PREVIEW:
    want = set()
    for e in stacks:
        vis = [L for L in e["lines"] if L["t"] < e["t1"]]
        if not vis: continue
        want.add(round(min(vis[-1]["t"] + 0.45, e["t1"] - 0.08, DUR - 0.05), 2))
        want |= {round(L["t"] + 0.06, 2) for L in vis if L["num"]}
    want |= {round(c["t0"] + 0.45, 2) for c in icons}
    want = sorted(want)
    if len(want) > 8: want = [want[int(k * (len(want) - 1) / 7)] for k in range(8)]
    if not want: want = [round(min(1.0, DUR / 2), 2)]
    shots = []
    for i in range(N):
        f = SRC.next()
        if any(abs(i / FPS - x) < 0.5 / FPS for x in want): shots.append(frame_at(i, f))
        if i / FPS > want[-1] + 0.1: break
    fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 4); print("preview", len(shots), "frames"); sys.exit()
tmp = os.path.join(OUTD, "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for i in range(N): enc.write(frame_at(i, SRC.next()))
enc.close(); SRC.close()
mix = fx.Mix(DUR); mix.add(fx.load_audio(voice), 0, -1)
if plan.get("music"): mix.music(P(plan["music"]["path"]), plan["music"]["start"], plan["music"]["db"])
SF, DB = {k: fx.load_audio(P(v)) for k, v in st["sfx"].items()}, st["sfx_db"]
def sfx(kind, t):
    name = st["sfx_for"].get(kind)
    if name and t < DUR - 0.1: mix.add(SF[name], max(0, t - 0.02), DB[name])
for e in stacks:
    sfx("stack", e["t0"])
    for k, L in enumerate(e["lines"]):
        if L["num"]: sfx("number", L["t"])
        elif k: sfx("line", L["t"])
        if L["strike"]: sfx("strike", L["t"] + SK["delay"])
for c in icons: sfx("icon", c["t0"])
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); mix.mux(tmp, out, st["lufs"]); print("wrote", out)
