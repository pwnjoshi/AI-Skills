"""Hindi / Hinglish vlog captions (9:16) on an already-cut talking-head take + its voice.

Bold 2-4 word captions in Devanagari (a bold Devanagari font: Nirmala UI Bold, Noto Sans Devanagari Bold, ...) in the lower third, one key word per caption popped into a
yellow box (or coloured yellow), dark stroke + soft shadow, a small title pill on top, optional warm vlog grade.

Devanagari needs real text shaping (matras such as  ि  sit BEFORE the consonant, conjuncts like  ल्क  /  फ्र  join).
PIL without libraqm (the usual pip build) would draw  ि  in the wrong place. All text is therefore shaped by ffmpeg's
drawtext filter (built with libharfbuzz) into grey masks, which are then coloured / stroked / shadowed with numpy.

Modes
  exact : the user types the exact lines (Devanagari, Hinglish or Latin). They are timed to the speech: the characters
          of all lines are spread over the voiced time (whisper word timings, pauses skipped), so each word gets a share
          proportional to its length. "5.2 | line" pins a line's start to 5.2 s; sync "segments" maps line k to whisper
          segment k when the counts match. *word* marks the highlighted word. This is the reliable mode.
  auto  : transcribe with a multilingual faster-whisper model ("small" by default; plan "whisper_model" or env
          HINDI_WHISPER_MODEL to change it; downloaded once, then cached), language "hi"
          (or plan "language"), word timestamps, captions straight from the transcript.
  roman : like auto but language defaults to "en" and Latin text is left as it is (Hinglish typed in Latin).

Usage: python scripts/hindi.py PLAN.json [--preview]
PLAN: {"video", "voice", "seconds", "face": {"cx","cy","h"}, "mode": "exact|auto|roman", "language": optional,
       "lines": ["पिछले साल *फ्री*", "5.2 | इस साल ..."], "sync": "chars|segments", "accent": [words, auto/roman modes],
       "auto_key": true, "highlight": "box|color", "title": "small top title", "grade": "warm|none", "sfx": true,
       "music": {"path","start","db"}, "whisper_model": "small", "out"}"""
import json, os, re, subprocess, sys, unicodedata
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
C = {k: tuple(v) for k, v in st["colors"].items()}; CA, TI, TM = st["caption"], st["title"], st["timing"]
P = fx.resolver(sys.argv[1])
voice = P(plan["voice"]); DUR = float(plan.get("seconds") or fx.duration(voice)); N = int(DUR * FPS)
MODE = plan.get("mode", "exact"); HL = plan.get("highlight", CA["highlight"])
if MODE not in ("exact", "auto", "roman"): raise SystemExit('mode must be "exact", "auto" or "roman"')
nfc = lambda s: unicodedata.normalize("NFC", s)

# ---------------------------------------------------------------- text shaping through ffmpeg drawtext (harfbuzz)
SHAPE = os.path.join(OUTD, "_shape"); os.makedirs(SHAPE, exist_ok=True)
FONT_SRC = fx.find_font(st["fonts"]["devanagari"], "devanagari")   # first installed font from style.json (Windows, macOS, Linux names)
def _faces(path):
    from fontTools.ttLib import TTCollection, TTFont
    return TTCollection(path).fonts if path.lower().endswith((".ttc", ".otc")) else [TTFont(path)]
def pick_face(path):
    """index of the face to use: style font.face_index[file] if set, else the first face with Devanagari glyphs named Bold"""
    faces = _faces(path); deva = [k for k, f in enumerate(faces) if 0x915 in (f.getBestCmap() or {})]
    if not deva: raise SystemExit(f"{os.path.basename(path)} has no Devanagari glyphs: install a Devanagari font "
                                  "(Noto Sans Devanagari, Nirmala UI, Kohinoor Devanagari) or put one in assets/fonts/ (see style.json fonts.devanagari)")
    fixed = (st["font"].get("face_index") or {}).get(os.path.basename(path))
    if fixed is not None: return int(fixed)
    bold = [k for k in deva if (faces[k]["name"].getDebugName(2) or "").strip().lower() == "bold"]
    return (bold or deva)[0]
FACE = pick_face(FONT_SRC)
print(f"devanagari font: {os.path.basename(FONT_SRC)} face {FACE}")
def font_file(idx):
    """copy the chosen face into the shaping folder once (drawtext loads face 0 of a collection; a local
    file name also avoids escaping a font path for drawtext on any OS)"""
    p = os.path.join(SHAPE, re.sub(r"[^A-Za-z0-9_.-]", "_", f"font_{os.path.splitext(os.path.basename(FONT_SRC))[0]}_{idx}.ttf"))
    if not os.path.exists(p): _faces(FONT_SRC)[idx].save(p)
    return p
def cmap_of(idx):
    from fontTools.ttLib import TTFont
    return set(TTFont(font_file(idx))["cmap"].getBestCmap())
CMAP = {}
def drawable(text, idx):
    """drop characters the font has no glyph for (emoji etc.); joiners / combining marks are kept"""
    if idx not in CMAP: CMAP[idx] = cmap_of(idx)
    keep, drop = [], []
    for ch in text:
        if ch.isspace() or ord(ch) in CMAP[idx] or ch in "\u200c\u200d": keep.append(ch)
        else: drop.append(ch)
    return re.sub(r"\s+", " ", "".join(keep)).strip(), drop

MASK = {}   # (text, size, face) -> (mask uint8 HxW cropped to ink columns, baseline y in the mask)
def shape(items):
    """render every (text, size, face) not cached yet: one ffmpeg call per (size, face) batch of rows"""
    todo = sorted({it for it in items if it not in MASK}, key=lambda x: (x[1], x[2]))
    groups = {}
    for it in todo: groups.setdefault((it[1], it[2]), []).append(it[0])
    for (size, face), texts in groups.items():
        ff = os.path.basename(font_file(face)); rh = int(size * 1.95); base = int(size * 1.28)
        for b0 in range(0, len(texts), 24):
            batch = texts[b0:b0 + 24]; cw = int(min(7800, max(size * (len(t) * 0.95 + 2) for t in batch))) // 2 * 2
            filt = []
            for k, t in enumerate(batch):
                open(os.path.join(SHAPE, f"t{k}.txt"), "w", encoding="utf-8").write(t)
                filt.append(f"drawtext=fontfile={ff}:textfile=t{k}.txt:fontsize={size}:fontcolor=white:x={size // 2}:y={k * rh + base}:y_align=baseline:expansion=none")
            ch = rh * len(batch)
            raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c=black:s={cw}x{ch}", "-vf", ",".join(filt) + ",format=gray",
                                  "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, cwd=SHAPE)
            if len(raw.stdout) != cw * ch: raise SystemExit("ffmpeg drawtext failed: " + raw.stderr.decode("utf-8", "replace")[-400:])
            img = np.frombuffer(raw.stdout, np.uint8).reshape(ch, cw)
            for k, t in enumerate(batch):
                row = img[k * rh:(k + 1) * rh]; cols = np.where(row.max(0) > 8)[0]
                if not len(cols): MASK[(t, size, face)] = (np.zeros((rh, 1), np.uint8), base); continue
                if cols[-1] >= cw - 2: print(f"warning: {ascii(t)} was cut at the shaping canvas edge")
                MASK[(t, size, face)] = (np.ascontiguousarray(row[:, cols[0]:cols[-1] + 1]), base)
FB = FACE
def wmask(t, size, face=FB): shape([(t, size, face)]); return MASK[(t, size, face)]

# ---------------------------------------------------------------- transcription (multilingual faster-whisper, cached)
def transcribe(lang):
    own = os.environ.get("REEL_WORDS_JSON")   # your own transcript instead of Whisper: {"words": [{"w","t0","t1"}]} or a list
    if own:
        d = json.load(open(own, encoding="utf-8")); w = [dict(x, w=nfc(x["w"])) for x in (d["words"] if isinstance(d, dict) else d)]
        return {"language": lang or "hi", "prob": 1.0, "words": w,
                "segments": [{"t0": w[0]["t0"], "t1": w[-1]["t1"], "text": " ".join(x["w"] for x in w)}] if w else []}
    cache = os.path.join(OUTD, f"words_ml_{lang or 'auto'}.json")
    key = {"src": os.path.abspath(voice), "size": os.path.getsize(voice), "mtime": round(os.path.getmtime(voice), 2), "lang": lang, "model": MODEL}
    if os.path.exists(cache):
        c = json.load(open(cache, encoding="utf-8"))
        if c.get("key") == key: return c
    from faster_whisper import WhisperModel
    try: m = WhisperModel(MODEL, device="cpu", compute_type="int8", local_files_only=True)
    except Exception:
        print(f"downloading the faster-whisper '{MODEL}' model once (small is about 0.5 GB) ...")
        m = WhisperModel(MODEL, device="cpu", compute_type="int8")
    pcm = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", voice, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
    segs, info = m.transcribe(pcm, word_timestamps=True, language=lang); segs = list(segs)
    c = {"key": key, "language": info.language, "prob": round(info.language_probability, 3),
         "words": [{"w": nfc(x.word.strip()), "t0": round(x.start, 3), "t1": round(x.end, 3)} for s in segs for x in s.words if x.word.strip()],
         "segments": [{"t0": round(s.start, 3), "t1": round(s.end, 3), "text": nfc(s.text.strip())} for s in segs]}
    json.dump(c, open(cache, "w", encoding="utf-8"), ensure_ascii=False, indent=1); return c

MODEL = plan.get("whisper_model") or os.environ.get("HINDI_WHISPER_MODEL") or TM.get("whisper_model", "small")
if MODEL.endswith(".en"): raise SystemExit(f'"{MODEL}" is an English-only whisper model: use a multilingual one (small, medium, large-v3)')
lang = plan.get("language", TM["language_exact"] if MODE == "exact" else (TM["language_auto"] if MODE == "auto" else "en"))
lang = None if lang in (None, "", "auto") else lang
T = transcribe(lang)
WORDS = [w for w in T["words"] if w["t0"] < DUR]; SEGS = [s for s in T["segments"] if s["t0"] < DUR]
print(f"whisper {MODEL} ({'auto' if lang is None else lang}): detected {T['language']} p={T['prob']}, {len(WORDS)} words")
if not WORDS: raise SystemExit("no speech found in the voice")

PUNCT = ",.।॥;:!?\"'“”‘’"
STOP = set(st["stop_hi"]) | set(fx.norm(x) for x in "a an the and or but so to of in on at for with is are was i you he she it we they me my".split())
def is_num(w): return any(ch.isdigit() for ch in w)
def clean(w): return w.strip().strip(PUNCT).strip()

# ---------------------------------------------------------------- lines -> timed words
def voiced(a, b):
    iv = []
    for w in WORDS:
        x0, x1 = max(a, w["t0"]), min(b, w["t1"])
        if x1 <= x0: continue
        if iv and x0 - iv[-1][1] < TM["merge_gap"]: iv[-1][1] = max(iv[-1][1], x1)
        else: iv.append([x0, x1])
    return iv or [[a, b]]
def mapper(iv):
    tot = sum(b - a for a, b in iv)
    def at(frac):
        r = frac * tot
        for a, b in iv:
            if r <= b - a + 1e-9: return a + r
            r -= b - a
        return iv[-1][1]
    return at

def layout(ws, size):
    """returns (gaps after each word, ink widths, total width); a box key word gets extra room so its box never touches a neighbour"""
    sp = int(size * CA["space"]); wid = [wmask(w["w"], size)[0].shape[1] for w in ws]
    gaps = [sp + (int(CA["box_pad"][0] * 1.3) if HL == "box" and ws[k]["key"] != ws[k + 1]["key"] else 0) for k in range(len(ws) - 1)] + [0]
    return gaps, wid, sum(wid) + sum(gaps)

chunks = []   # {"words": [{"w","t0","t1","key"}], "t0", "t1"}
def split_line(ws, mx):
    """split at typed punctuation first (, : ; । .), then into the fewest balanced chunks of <= mx words that fit one row"""
    parts, cur = [], []
    for w in ws:
        cur.append(w)
        if w["w"].endswith(tuple(",:;।.")): parts.append(cur); cur = []
    if cur: parts.append(cur)
    out = []
    for part in parts:
        for w in part: w["w"] = w["w"].rstrip(",:;।.") or w["w"]
        lo = -(-len(part) // mx); cand = None
        for n in range(lo, len(part) + 1):
            k = len(part) / n; c = [part[int(round(i * k)):int(round((i + 1) * k))] for i in range(n)]
            if cand is None: cand = c
            if all(layout(x, CA["size"])[2] <= CA["max_w"] * W for x in c): cand = c; break
        out += cand
    return out
def auto_key(ws):
    cand = [w for w in ws if clean(w["w"]) and clean(w["w"]) not in STOP and fx.norm(w["w"]) not in STOP]
    if not cand or (len(ws) == 1 and not plan.get("key_single", False)): return
    num = [w for w in cand if is_num(w["w"])]
    (num[0] if num else max(cand, key=lambda w: len(clean(w["w"]))))["key"] = True

if MODE == "exact":
    raw = [l for l in (plan.get("lines") or []) if l.strip()]
    if not raw: raise SystemExit('exact mode needs "lines": the exact caption lines in the order they are spoken')
    lines = []
    for l in raw:
        m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*\|\s*(.*)$", l); pin = float(m.group(1)) if m else None; txt = nfc(m.group(2) if m else l)
        words, inkey = [], False
        for tok in txt.split():   # *key* marks the highlighted word; *two words* spans
            s, e = tok.startswith("*"), tok.endswith("*") and len(tok) > 1
            key = inkey or s; core = tok.strip("*")
            if s and not e: inkey = True
            if e: inkey = False
            core, drop = drawable(core, FB)
            if drop: print(f"warning: the Devanagari font has no glyph for {ascii(''.join(drop))} in {ascii(tok)}; dropped")
            if core: words.append({"w": core, "key": key})
        if words: lines.append({"pin": pin, "words": words, "text": txt})
    if any(l["pin"] is not None and l["pin"] >= DUR for l in lines): raise SystemExit("a pinned line starts after the end of the video")
    first, last = WORDS[0]["t0"], min(DUR, WORDS[-1]["t1"])
    sync = plan.get("sync", "chars")
    if sync == "segments" and len(SEGS) != len(lines):
        print(f"warning: sync 'segments' needs one line per whisper segment ({len(SEGS)} segments, {len(lines)} lines); using 'chars'"); sync = "chars"
    if sync == "segments":
        sections = [(s["t0"], min(DUR, s["t1"]), [l]) for s, l in zip(SEGS, lines)]
    else:
        sections, cur = [], []
        for l in lines:
            if l["pin"] is not None and cur: sections.append(cur); cur = []
            cur.append(l)
        sections_l = sections + [cur]; sections = []
        for k, ls in enumerate(sections_l):
            a = ls[0]["pin"] if ls[0]["pin"] is not None else first
            b = sections_l[k + 1][0]["pin"] if k + 1 < len(sections_l) else last
            if b <= a + 0.1: raise SystemExit(f"pinned times must increase and leave room for speech (line {ascii(ls[0]['text'][:30])})")
            sections.append((a, b, ls))
    for a, b, ls in sections:
        at = mapper(voiced(a, b)); allw = [w for l in ls for w in l["words"]]
        wt = [max(1, len(re.sub(r"\W", "", w["w"])) or len(w["w"])) for w in allw]; tot = float(sum(wt)); c = 0
        for w, n in zip(allw, wt): w["t0"], w["t1"] = at(c / tot), at((c + n) / tot); c += n
        for l in ls:
            for g in split_line(l["words"], CA["max_words"]):
                if not any(w["key"] for w in g) and plan.get("auto_key", True) and not any(w["key"] for w in l["words"]): auto_key(g)
                chunks.append({"words": g})
else:
    acc = {nfc(x).lower() for x in plan.get("accent", [])}; cur = []
    for k, w in enumerate(WORDS):
        core, drop = drawable(clean(w["w"]), FB)
        if drop: print(f"warning: no glyph for {ascii(''.join(drop))} in a transcribed word; dropped")
        if core: cur.append({"w": core, "t0": w["t0"], "t1": min(w["t1"], DUR), "key": core.lower() in acc})
        nxt = WORDS[k + 1]["t0"] if k + 1 < len(WORDS) else 1e9
        if cur and (len(cur) >= CA["max_words"] or w["w"].rstrip().endswith(tuple(",.।?!")) or nxt - w["t1"] > TM["punct_gap"]):
            chunks.append({"words": cur}); cur = []
    if cur: chunks.append({"words": cur})
    if not acc:
        for ch in chunks: auto_key(ch["words"])
    txt = " ".join(w["w"] for w in WORDS); dev = sum(0x900 <= ord(c) <= 0x97F for c in txt); let = sum(c.isalpha() for c in txt)
    if MODE == "auto" and let and dev / let < 0.5:
        print(f"warning: only {dev}/{let} letters of the transcript are Devanagari (detected language {T['language']}); check the captions or use exact mode")
    print("transcript:", txt)

for k, ch in enumerate(chunks):
    ws = ch["words"]; ch["t0"] = max(0.0, ws[0]["t0"] - CA["lead"])
    nxt = chunks[k + 1]["words"][0]["t0"] - CA["lead"] if k + 1 < len(chunks) else 1e9
    ch["t1"] = min(max(ws[-1]["t1"] + CA["hold_last"], ch["t0"] + CA["min_chunk"]), nxt, DUR)
    if k + 1 == len(chunks): ch["t1"] = min(DUR, max(ch["t1"], ws[-1]["t1"] + CA["hold_last"]))
    keys = [w for w in ws if w["key"]]; ch["key_t"] = keys[0]["t0"] if keys else None
chunks = [c for c in chunks if c["t1"] - c["t0"] > 0.05 and c["t0"] < DUR]
print("chunks:", [(round(float(c["t0"]), 2), round(float(c["t1"]), 2), " ".join(("*" + w["w"] + "*") if w["key"] else w["w"] for w in c["words"])) for c in chunks])

# ---------------------------------------------------------------- caption images
def dil(m, r):
    if r <= 0: return m
    return cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
def colour(mask, col, alpha=1.0):
    im = np.zeros(mask.shape + (4,), np.uint8); im[..., :3] = col; im[..., 3] = (mask.astype(np.float32) * alpha).astype(np.uint8); return Image.fromarray(im, "RGBA")
def fit_chunk(ws):
    """one line at caption.size; too wide -> two balanced lines; still too wide -> shrink (floor caption.min_size)"""
    maxw = CA["max_w"] * W; size = CA["size"]
    sp, wid, tw = layout(ws, size)
    if tw <= maxw: return size, [ws]
    rows = [ws]
    if len(ws) > 1:
        best = min(range(1, len(ws)), key=lambda c: max(layout(ws[:c], size)[2], layout(ws[c:], size)[2])); rows = [ws[:best], ws[best:]]
    widest = max(layout(r, size)[2] for r in rows)
    if widest > maxw: size = max(CA["min_size"], int(size * maxw / widest))
    if max(layout(r, size)[2] for r in rows) > maxw: print(f"note: caption {ascii(' '.join(w['w'] for w in ws))} is wider than the frame at the minimum size")
    return size, rows

def build_chunk(ch):
    ws = ch["words"]; size, rows = fit_chunk(ws); ch["size"] = size
    rh = int(size * 1.95); base = int(size * 1.28); pitch = int(size * 1.32) + CA["line_gap"]
    pad = CA["stroke"] + CA["shadow_blur"] * 3 + 30
    widths = [layout(r, size)[2] for r in rows]; cw = max(widths) + 2 * pad; chh = rh + pitch * (len(rows) - 1) + 2 * pad
    plain = np.zeros((chh, cw), np.uint8); nokey = np.zeros((chh, cw), np.uint8); keys = []
    for ri, r in enumerate(rows):
        gaps, wid, tw = layout(r, size); x = pad + (cw - 2 * pad - tw) // 2; y = pad + ri * pitch
        for w, wd, sp in zip(r, wid, gaps):
            m, _ = wmask(w["w"], size); sl = (slice(y, y + rh), slice(x, x + wd))
            plain[sl] = np.maximum(plain[sl], m)
            if w["key"]: keys.append((x, y, wd, m, w))
            else: nokey[sl] = np.maximum(nokey[sl], m)
            x += wd + sp
    def base_img(m):
        im = Image.new("RGBA", (cw, chh), (0, 0, 0, 0)); st_m = dil(m, CA["stroke"])
        sh = cv2.GaussianBlur(np.roll(np.roll(dil(m, CA["stroke"] + 2), CA["shadow_off"][1], 0), CA["shadow_off"][0], 1), (0, 0), CA["shadow_blur"])
        im.alpha_composite(colour(sh, C["shadow"], CA["shadow_alpha"])); im.alpha_composite(colour(st_m, C["stroke"])); im.alpha_composite(colour(m, C["text"]))
        return im
    ch["plain"] = base_img(plain); ch["nokey"] = base_img(nokey) if keys else ch["plain"]
    # key sprites: merge consecutive key words on the same row into one box
    ch["sprites"] = []; groups = []
    for k in keys:
        if groups and groups[-1][-1][1] == k[1] and ws.index(k[4]) == ws.index(groups[-1][-1][4]) + 1: groups[-1].append(k)
        else: groups.append([k])
    for g in groups:
        x0 = g[0][0]; x1 = g[-1][0] + g[-1][2]; y = g[0][1]; px, py = CA["box_pad"]
        top, bot = y + base - int(size * 1.02), y + base + int(size * 0.40)   # headline (shirorekha) to below the u-matra
        m = np.zeros((chh, cw), np.uint8)
        for (x, yy, wd, mm, _) in g: sl = (slice(yy, yy + rh), slice(x, x + wd)); m[sl] = np.maximum(m[sl], mm)
        bx0, by0, bx1, by1 = x0 - px, top - py, x1 + px, bot + py; e = 40
        sx0, sy0, sx1, sy1 = max(0, bx0 - e), max(0, by0 - e), min(cw, bx1 + e), min(chh, by1 + e)
        spr = Image.new("RGBA", (sx1 - sx0, sy1 - sy0), (0, 0, 0, 0)); mc = m[sy0:sy1, sx0:sx1]
        if HL == "box":
            bm = Image.new("L", spr.size, 0); ImageDraw.Draw(bm).rounded_rectangle([bx0 - sx0, by0 - sy0, bx1 - sx0, by1 - sy0], CA["box_radius"], fill=255)
            sh = bm.filter(ImageFilter.GaussianBlur(CA["shadow_blur"])); shi = Image.new("RGBA", spr.size, C["shadow"] + (0,))
            shi.putalpha(sh.point(lambda v: int(v * CA["shadow_alpha"] * 0.8))); spr.alpha_composite(shi, (CA["shadow_off"][0], CA["shadow_off"][1]))
            box = Image.new("RGBA", spr.size, C["key_box"] + (0,)); box.putalpha(bm); spr.alpha_composite(box)
            spr.alpha_composite(colour(mc, C["key_text"]))
        else:
            sh = cv2.GaussianBlur(dil(mc, CA["stroke"] + 2), (0, 0), CA["shadow_blur"])
            spr.alpha_composite(colour(sh, C["shadow"], CA["shadow_alpha"])); spr.alpha_composite(colour(dil(mc, CA["stroke"]), C["stroke"])); spr.alpha_composite(colour(mc, C["key_color"]))
        ch["sprites"].append({"im": spr, "cx": (sx0 + sx1) / 2 - cw / 2, "cy": (sy0 + sy1) / 2 - chh / 2, "t": g[0][4]["t0"]})
    ch["w"], ch["h"] = cw, chh

shape([(w["w"], CA["size"], FB) for c in chunks for w in c["words"]])
for c in chunks: build_chunk(c)

def build_title(text):
    text, drop = drawable(nfc(text), FB)
    if drop: print(f"warning: no glyph for {ascii(''.join(drop))} in the title; dropped")
    if not text: return None
    size = TI["size"]; m, base = wmask(text, size, FB)
    while m.shape[1] > W * 0.8 and size > 28: size -= 2; m, base = wmask(text, size, FB)
    px, py = TI["pad"]; dot = TI["dot"]; top, bot = base - int(size * 1.05), base + int(size * 0.42)
    w = m.shape[1] + 2 * px + dot * 2 + 14; h = bot - top + 2 * py
    im = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0)); bg = Image.new("L", im.size, 0)
    ImageDraw.Draw(bg).rounded_rectangle([20, 20, 20 + w, 20 + h], min(TI["radius"], h // 2), fill=int(255 * TI["bg_alpha"]))
    b = Image.new("RGBA", im.size, C["title_bg"] + (0,)); b.putalpha(bg); im.alpha_composite(b)
    d = ImageDraw.Draw(im); cy = 20 + h / 2; dx = 20 + px
    d.ellipse([dx, cy - dot, dx + 2 * dot, cy + dot], fill=C["title_dot"] + (255,))
    im.alpha_composite(colour(m[max(0, top):bot], C["title_text"]), (int(dx + 2 * dot + 14), int(20 + py)))
    return im
TITLE = build_title(plan["title"]) if (plan.get("title") or "").strip() else None

# ---------------------------------------------------------------- grade
GR = st["grade"].get(plan.get("grade", "none")) if plan.get("grade", "none") != "none" else None
if plan.get("grade", "none") not in ("none", *st["grade"].keys()): raise SystemExit("grade must be none or one of " + ", ".join(st["grade"]))
if GR:
    x = np.arange(256, dtype=np.float32) / 255; base_c = x ** GR["gamma"] * (255 - GR["lift"]) + GR["lift"]
    LUT = [np.clip(base_c * GR[c], 0, 255).astype(np.uint8) for c in "bgr"]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 1.414
    VIG = (1 - GR["vignette"] * np.clip(r, 0, 1) ** 2)[..., None].astype(np.float32)
def grade(img):
    if not GR: return img
    f = np.dstack([cv2.LUT(img[..., k], LUT[k]) for k in range(3)]).astype(np.float32)
    g = f.mean(2, keepdims=True); f = (g + (f - g) * GR["sat"]) * VIG
    return np.clip(f, 0, 255).astype(np.uint8)

# ---------------------------------------------------------------- frame
def frame_at(i, f):
    t = i / FPS; img = grade(f)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if TITLE: fx.paste(lay, TITLE, W / 2, TI["y"], 1, 0, fx.clamp01(t / TI["fade"]) if TI["fade"] > 0 else 1)
    for c in chunks:
        if not (c["t0"] <= t < c["t1"]): continue
        p = (t - c["t0"]) / CA["enter"]; sc = CA["enter_scale"] + (1 - CA["enter_scale"]) * fx.back_out(p, 1.6); a = fx.clamp01(p * 2.5)
        popped = c["key_t"] is not None and t >= c["key_t"]
        fx.paste(lay, c["nokey"] if popped else c["plain"], W / 2, CA["y"], sc, 0, a)
        for s in c["sprites"]:
            if not popped: continue
            q = (t - c["key_t"]) / CA["key_pop"]; ks = 0.55 + 0.45 * fx.back_out(q, 2.4)
            fx.paste(lay, s["im"], W / 2 + s["cx"] * sc, CA["y"] + s["cy"] * sc, sc * ks, CA["box_tilt"] * fx.ease_out(q) if HL == "box" else 0, a * fx.clamp01(q * 3))
    bb = lay.getbbox()
    if not bb: return img
    x0, y0, x1, y1 = bb; img = np.ascontiguousarray(img).copy()
    img[y0:y1, x0:x1] = fx.composite(img[y0:y1, x0:x1], lay.crop(bb)); return img

# ---------------------------------------------------------------- preview sheet or full render
SRC = fx.Stream(P(plan["video"]), W, H, FPS)
if PREVIEW:
    want = sorted({round(min(c["t1"] - 0.06, (c["key_t"] + CA["key_pop"] + 0.1) if c["key_t"] is not None else c["t0"] + 0.3), 2) for c in chunks})
    if len(want) > 8: want = [want[int(k * (len(want) - 1) / 7)] for k in range(8)]
    shots = []
    for i in range(N):
        f = SRC.next()
        if any(abs(i / FPS - x) < 0.5 / FPS for x in want): shots.append(frame_at(i, f))
        if i / FPS > want[-1] + 0.1: break
    SRC.close(); fx.sheet(shots, os.path.join(OUTD, "preview_sheet.jpg"), 4, [f"{x:.2f}s" for x in want]); print("preview", len(shots), "frames"); sys.exit()
tmp = os.path.join(OUTD, "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for i in range(N): enc.write(frame_at(i, SRC.next()))
enc.close(); SRC.close()
mix = fx.Mix(DUR); mix.add(fx.load_audio(voice), 0, -1)
if plan.get("music"): mix.music(P(plan["music"]["path"]), plan["music"]["start"], plan["music"]["db"])
if plan.get("sfx", False):
    pop = fx.load_audio(P(st["sfx"]["pop"]))
    for c in chunks:
        if c["key_t"] is not None and c["key_t"] < DUR - 0.1: mix.add(pop, max(0, c["key_t"] - 0.02), st["sfx_db"]["pop"])
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"])); mix.mux(tmp, out, st["lufs"]); print("wrote", out)
