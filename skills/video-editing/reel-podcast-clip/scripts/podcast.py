"""Podcast clip (9:16) for two speakers.

Sources: either two camera videos (one per speaker: plan "a"/"b" with "video") or one wide video with two crop boxes
(plan "wide": {"video", "ss", "boxes": {"a": [x, y, w, h], "b": [...]}} - pixels of the source, or 0-1 fractions).
Audio: one mixed track ("audio"; blank = camera A's sound, or the wide video's sound). Camera B's own sound is never used.

Layouts:  "stack"  - speaker A top, B bottom, a divider with the show-name pill; active speaker glows, the other dims
          "active" - full frame on whoever is talking, hard cuts on speaker turns (very short turns don't cut)
          "auto"   - stack, punching to full frame on the active speaker during long turns, back to stack on the change
Speaker turns: from per-speaker audio tracks ("a": {"track"}, "b": {"track"}; RMS energy per track with hysteresis),
otherwise typed ("turns": "0-4.2 A, 4.2-9 B" or lines "word | A" / "5.3 | B"). There is NO speaker detection from one mixed
track (no diarization model is installed): without tracks or typed turns, "stack" still works (captions coloured as A,
no glow) and "active"/"auto" stop with a message.
Captions: word-timed (fx.transcribe on the mixed audio), 2-4 words, white with the spoken word in the speaker's colour
(A yellow, B cyan), never straddling a speaker change. Name tags per speaker, optional progress bar and show-title pill.

Usage: python podcast.py PLAN.json [--preview]
PLAN: {"layout": "stack"|"active"|"auto", "a": {"video", "ss", "name", "face": {"cx","cy"}, "track"}, "b": {...},
       "wide": optional (see above), "audio": optional, "audio_ss": optional, "seconds": optional,
       "turns": optional, "show_title": "", "progress": true, "punch_min": optional, "music": {"path","start","db"}, "out"}"""
import json, os, re, subprocess, sys, hashlib
import numpy as np, cv2
from PIL import Image, ImageDraw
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
LA, GL, TG, PI, CA, PR, TU, EN, AU, ZO = (st[k] for k in ("layout", "glow", "tags", "pill", "captions", "progress", "turns", "energy", "auto", "zoom"))
SPK = {"A": C["a"], "B": C["b"], None: C["neutral"]}
LAYOUT = (plan.get("layout") or "stack").lower()
if LAYOUT not in ("stack", "active", "auto"): raise SystemExit('layout must be "stack", "active" or "auto"')

# ---------------------------------------------------------------- sources
def probe(path):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation",
                        "-of", "json", path], capture_output=True, text=True).stdout
    s = json.loads(o or "{}").get("streams") or []
    if not s: raise SystemExit(f"no video stream in {path}")
    w, h = int(s[0]["width"]), int(s[0]["height"])
    rot = next((abs(int(float(d.get("rotation", 0)))) for d in s[0].get("side_data_list", []) if "rotation" in d), 0)
    return (h, w) if rot in (90, 270) else (w, h)
def has_audio(path):
    return bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", path],
                               capture_output=True, text=True).stdout.strip())

class Reader:
    """sequential frames of one video from ss, scaled to fit inside 1920x1920 (no upscaling); holds the last frame at the end"""
    def __init__(self, path, ss):
        w, h = probe(path); s = min(1.0, 1920 / max(w, h)); self.w, self.h = int(w * s) // 2 * 2, int(h * s) // 2 * 2
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{ss:.3f}", "-i", path, "-an", "-vf", f"fps={FPS},scale={self.w}:{self.h}",
                                   "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.last = None; self.name = os.path.basename(path)
    def next(self):
        b = self.p.stdout.read(self.w * self.h * 3)
        if len(b) == self.w * self.h * 3: self.last = np.frombuffer(b, np.uint8).reshape(self.h, self.w, 3)
        if self.last is None: raise SystemExit("no frames from " + self.name)
        return self.last
    def close(self): self.p.kill()

A, B = plan.get("a") or {}, plan.get("b") or {}
NAMES = {"A": (A.get("name") or "").strip(), "B": (B.get("name") or "").strip()}
WIDE = plan.get("wide")
srcs = {}   # who -> dict(path, ss, region fn, focal)
if WIDE:
    wp = P(WIDE["video"])
    if not os.path.exists(wp): raise SystemExit(f"wide video not found: {wp}")
    ww, wh = probe(wp); boxes = WIDE.get("boxes") or {}
    for who in ("a", "b"):
        bx = boxes.get(who)
        if not bx or len(bx) != 4: raise SystemExit(f'wide mode needs boxes.{who} = [x, y, w, h] (pixels of the source, or 0-1 fractions)')
        bx = [float(v) for v in bx]
        if max(bx) <= 1.0: bx = [bx[0] * ww, bx[1] * wh, bx[2] * ww, bx[3] * wh]
        x, y, w_, h_ = bx
        if w_ < 40 or h_ < 40 or x < 0 or y < 0 or x + w_ > ww + 1 or y + h_ > wh + 1:
            raise SystemExit(f"box {who.upper()} {[int(v) for v in bx]} must lie inside the {ww}x{wh} video and be at least 40 px")
        srcs[who.upper()] = {"box": (x / ww, y / wh, w_ / ww, h_ / wh)}
    WSS = float(WIDE.get("ss") or 0)
    if WSS >= fx.duration(wp) - 0.5: raise SystemExit(f"wide video start {WSS:g} s is past the end of the clip")
else:
    for who, d in (("A", A), ("B", B)):
        if not d.get("video"): raise SystemExit(f'speaker {who} needs "video" (or use "wide" with two boxes)')
        p = P(d["video"])
        if not os.path.exists(p): raise SystemExit(f"speaker {who} video not found: {p}")
        ss = float(d.get("ss") or 0); L = fx.duration(p)
        if ss >= L - 0.5: raise SystemExit(f"speaker {who}: start {ss:g} s is past the end of {os.path.basename(p)} ({L:.1f} s)")
        fc = d.get("face") or {}
        srcs[who] = {"path": p, "ss": ss, "len": L, "focal": (float(fc.get("cx", 0.5)), float(fc.get("cy", 0.42)))}

# ---------------------------------------------------------------- audio (one mixed track) + optional per-speaker tracks
tracks = {w: P(d["track"]) for w, d in (("A", A), ("B", B)) if d.get("track")}
for w, p in tracks.items():
    if not os.path.exists(p): raise SystemExit(f"speaker {w} audio track not found: {p}")
if len(tracks) == 1: raise SystemExit("give an audio track for BOTH speakers (or none and type the turns)")
if plan.get("audio"):
    MIXSRC = P(plan["audio"]); ASS = float(plan.get("audio_ss") or 0)
    if not os.path.exists(MIXSRC): raise SystemExit(f"audio not found: {MIXSRC}")
elif tracks: MIXSRC, ASS = None, float(plan.get("audio_ss") or 0)          # mix = the two tracks summed
elif WIDE: MIXSRC, ASS = wp, WSS
else: MIXSRC, ASS = srcs["A"]["path"], srcs["A"]["ss"]
if MIXSRC and not has_audio(MIXSRC): raise SystemExit(f"{os.path.basename(MIXSRC)} has no sound: give the mixed audio track")
alen = (fx.duration(MIXSRC) if MIXSRC else min(fx.duration(p) for p in tracks.values())) - ASS
if alen < 1: raise SystemExit("the audio is shorter than 1 s after its start time")
DUR = min(float(plan.get("seconds") or alen), alen); N = int(DUR * FPS)
if MIXSRC: mixed = fx.load_audio(MIXSRC, ASS, DUR)
else:
    ta, tb = fx.load_audio(tracks["A"], ASS, DUR), fx.load_audio(tracks["B"], ASS, DUR); n = min(len(ta), len(tb)); mixed = ta[:n] + tb[:n]
key = hashlib.md5(json.dumps([MIXSRC, sorted(tracks.items()), ASS, DUR] + ([os.path.getsize(MIXSRC), round(os.path.getmtime(MIXSRC))] if MIXSRC else [])).encode()).hexdigest()[:10]
voice = os.path.join(OUTD, f"_voice_{key}.wav")
if MIXSRC and MIXSRC.lower().endswith(".wav") and ASS == 0: voice = MIXSRC   # transcribe the given wav itself
elif not os.path.exists(voice):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(fx.SR), "-ac", "2", "-i", "-", "-ac", "1", voice], input=mixed.tobytes(), check=True)
words = [w for w in fx.transcribe(voice, os.path.join(OUTD, "words.json")) if w["t0"] < DUR]
order = [fx.norm(w["w"]) for w in words]
for who, s in srcs.items():
    if "len" in s and s["len"] - s["ss"] < DUR - 0.2: print(f"note: speaker {who}'s video ends {s['len'] - s['ss']:.1f} s in; its last frame holds")

# ---------------------------------------------------------------- speaker turns
def at_word(raw, what):
    raw = raw.strip()
    try: t = float(raw)
    except ValueError: t = None
    if t is not None:
        if not 0 <= t < DUR: raise SystemExit(f"{what}: {t:g} s is outside the {DUR:.1f} s clip")
        return t
    word, _, nth = raw.partition("#"); nth = int(nth or 1); n = fx.norm(word)
    hits = [k for k, x in enumerate(order) if x == n and x]
    if len(hits) < nth: raise SystemExit(f'{what}: "{raw}" is said {len(hits)} time(s) in the first {DUR:.1f} s, not {nth}. Spoken: ' + " ".join(w["w"] for w in words[:90]))
    return max(0.0, words[hits[nth - 1]]["t0"] - 0.05)

RANGE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*([AaBb])\s*$")
def typed_turns(spec):
    segs = []   # (t0, t1 or None, who)
    items = spec if isinstance(spec, list) else [x for x in re.split(r"[,\n]", spec) if x.strip()]
    for it in items:
        if isinstance(it, dict):
            who = str(it.get("who", "")).upper()
            if who not in ("A", "B"): raise SystemExit(f'turn {it}: "who" must be A or B')
            if "t0" in it: segs.append((float(it["t0"]), float(it["t1"]) if it.get("t1") not in (None, "") else None, who))
            else: segs.append((at_word(str(it.get("at", it.get("t", ""))), f"turn {it}"), None, who))
            continue
        m = RANGE.match(it)
        if m:
            t0, t1 = float(m.group(1)), float(m.group(2))
            if t1 <= t0: raise SystemExit(f'turn "{it.strip()}": the end must be after the start')
            segs.append((t0, t1, m.group(3).upper())); continue
        if "|" in it:
            a, _, who = it.partition("|"); who = who.strip().upper()
            if who not in ("A", "B"): raise SystemExit(f'turn "{it.strip()}": after the | write A or B')
            segs.append((at_word(a, f'turn "{it.strip()}"'), None, who)); continue
        raise SystemExit(f'turn "{it.strip()}" not understood. Write "0-4.2 A, 4.2-9 B" or one "spoken word | A" per line')
    segs.sort(key=lambda s: s[0]); out = []
    for k, (t0, t1, who) in enumerate(segs):
        nxt = segs[k + 1][0] if k + 1 < len(segs) else DUR
        if t1 is not None and t1 < nxt - 0.05 and k + 1 < len(segs): print(f"note: gap {t1:.2f}-{nxt:.2f} s after a {who} turn: {who} stays on until the next turn")
        end = nxt if k + 1 < len(segs) else DUR
        if t0 >= DUR: print(f"note: turn at {t0:.2f} s is past the {DUR:.1f} s end; ignored"); continue
        if end - t0 > 0.01: out.append([float(t0), float(end), who])
    if not out: return []
    if out[0][0] > 0.01: print(f"note: first turn starts at {out[0][0]:.2f} s; speaker {out[0][2]} is shown from 0"); out[0][0] = 0.0
    merged = []
    for t in out:
        if merged and merged[-1][2] == t[2]: merged[-1][1] = t[1]
        else: merged.append(t)
    return merged

def energy_turns(pa, pb):
    hop = int(EN["hop"] * fx.SR); sm = max(1, int(EN["smooth"] / EN["hop"]))
    def db(path):
        x = fx.load_audio(path, ASS, DUR).mean(1); n = len(x) // hop
        p = (x[:n * hop].reshape(n, hop) ** 2).mean(1); p = np.convolve(p, np.ones(sm) / sm, mode="same")
        return 10 * np.log10(p + 1e-12)
    da, dbb = db(pa), db(pb); n = min(len(da), len(dbb)); da, dbb = da[:n], dbb[:n]
    fa = max(EN["floor_db"], np.percentile(da, 95) - EN["floor_below_p95"]); fb = max(EN["floor_db"], np.percentile(dbb, 95) - EN["floor_below_p95"])
    cur, cand, since, sw = None, None, 0, []
    hold = max(1, int(EN["min_hold"] / EN["hop"]))
    for i in range(n):
        on_a, on_b = da[i] > fa, dbb[i] > fb
        if on_a and on_b: c = "A" if da[i] - dbb[i] >= EN["margin_db"] else "B" if dbb[i] - da[i] >= EN["margin_db"] else cur
        else: c = "A" if on_a else "B" if on_b else cur
        if c is None or c == cur: cand = None; continue
        if c != cand: cand, since = c, i
        if i - since + 1 >= hold or cur is None:
            cur = c; sw.append([since * EN["hop"] if sw else 0.0, c]); cand = None
    if not sw: raise SystemExit("no speech found in either speaker track (are they silent or very quiet?)")
    turns = [[float(s[0]), float(sw[k + 1][0]) if k + 1 < len(sw) else DUR, s[1]] for k, s in enumerate(sw)]
    out = []
    for t in turns:   # very short turns are folded into the previous one
        if out and t[1] - t[0] < EN["min_turn"]: out[-1][1] = t[1]; continue
        if out and out[-1][2] == t[2]: out[-1][1] = t[1]; continue
        out.append(t)
    return out

if tracks:
    TURNS = energy_turns(tracks["A"], tracks["B"]); TSRC = "energy of the two speaker tracks"
    if plan.get("turns"): print("note: speaker tracks given, so the typed turns are ignored")
elif plan.get("turns"): TURNS = typed_turns(plan["turns"]); TSRC = "typed turns"
else:
    TURNS = []; TSRC = "none"
    if LAYOUT != "stack": raise SystemExit(f'"{LAYOUT}" layout needs speaker turns: give an audio track per speaker or type turns like "0-4.2 A, 4.2-9 B". '
                                           "Speakers are not detected from one mixed track.")
    print("note: no speaker turns - captions are coloured as speaker A and no one glows")
def who_at(t):
    for t0, t1, w in TURNS:
        if t0 <= t < t1: return w
    return TURNS[-1][2] if TURNS and t >= TURNS[-1][1] else None

# shots for "active" (very short turns keep the previous shot) and punches for "auto"
SHOTS = []
for t0, t1, w in TURNS:
    if SHOTS and (t1 - t0 < TU["min_shot"] or SHOTS[-1][2] == w): SHOTS[-1][1] = t1; continue
    SHOTS.append([max(0.0, t0 - TU["lead"]) if SHOTS else 0.0, t1, w])
for a, b in zip(SHOTS, SHOTS[1:]): a[1] = b[0]
PMIN = float(plan.get("punch_min") or AU["punch_min"])
PUNCH = []
for t0, t1, w in TURNS:
    p0, p1 = t0 + AU["delay"], min(t1, DUR) - AU["end_before"]
    if t1 - t0 >= PMIN and p1 - p0 >= AU["min_hold"]: PUNCH.append((p0, p1, w))

DIV = int(H * float(plan.get("split") or LA["split"]))
def layout_at(t):
    """-> (div y, punched speaker or None, amount 0..1 of 'full frame')"""
    if LAYOUT == "active":
        w = next((s[2] for s in SHOTS if s[0] <= t < s[1]), SHOTS[-1][2])
        return (H if w == "A" else 0), w, 1.0
    if LAYOUT == "auto":
        for p0, p1, w in PUNCH:
            if p0 <= t < p1 + AU["shrink"]:
                amt = fx.ease_io((t - p0) / AU["grow"]) if t < p1 else 1 - fx.ease_io((t - p1) / AU["shrink"])
                return int(round(DIV + (H - DIV) * amt if w == "A" else DIV * (1 - amt))), w, amt
    return DIV, None, 0.0

# active-speaker glow, smoothed per frame (precomputed so previews match the render)
GLOW = {"A": np.zeros(N + 1), "B": np.zeros(N + 1)}
k = 1 / max(1, GL["fade"] * FPS)
for who in ("A", "B"):
    g = 0.0
    for i in range(N + 1):
        g += ((1.0 if who_at(i / FPS) == who else 0.0) - g) * min(1.0, k * 2.2); GLOW[who][i] = g

# ---------------------------------------------------------------- views
def view(frame, who, tw, th, zoom=1.0):
    """tw x th crop of speaker `who` from its source frame, centred on the face (two cameras) or inside its box (wide)"""
    fh, fw = frame.shape[:2]; s = srcs[who]; R = tw / th
    if "box" in s: bx, by, bw, bh = s["box"]; rx, ry, rw, rh = bx * fw, by * fh, bw * fw, bh * fh; fxp, fyp = rx + rw / 2, ry + rh / 2
    else: rx, ry, rw, rh = 0, 0, fw, fh; fxp, fyp = s["focal"][0] * fw, s["focal"][1] * fh
    cw = min(rw, rh * R) / zoom; ch = cw / R
    x0 = min(max(fxp - cw / 2, rx), rx + rw - cw); y0 = min(max(fyp - ch / 2, ry), ry + rh - ch)
    x0, y0 = int(round(x0)), int(round(y0)); cw, ch = max(2, int(round(cw))), max(2, int(round(ch)))
    crop = frame[y0:y0 + ch, x0:x0 + cw]
    return cv2.resize(crop, (tw, th), interpolation=cv2.INTER_AREA if cw > tw else cv2.INTER_LINEAR)

# ---------------------------------------------------------------- overlays
TAGC = {}
def tag_img(name, who, active):
    k_ = (name, who, active)
    if k_ not in TAGC:
        f = F("tag", TG["size"]); bb = f.getbbox(name); px, py = TG["pad"]; dot = TG["dot"]
        w, h = int(bb[2] - bb[0] + 2 * px + dot + 12), int(TG["size"] * 1.1 + 2 * py); m = 8
        im = Image.new("RGBA", (w + 2 * m, h + 2 * m), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([m, m, m + w, m + h], TG["radius"], fill=C["tag_bg"] + (TG["bg_alpha"],),
                            outline=(SPK[who] + (255,)) if active else None, width=TG["ring"])
        d.ellipse([m + px, m + h / 2 - dot / 2, m + px + dot, m + h / 2 + dot / 2], fill=(SPK[who] if active else C["tag_dot_idle"]) + (255,))
        asc = f.getbbox("Hg"); d.text((m + px + dot + 12 - bb[0], m + py + (TG["size"] * 1.1 - (asc[1] + asc[3])) / 2), name, font=f, fill=C["tag_text"] + (255,))
        TAGC[k_] = im
    return TAGC[k_]
def draw_tag(lay, who, x, y, g, a=1.0):
    if not NAMES[who] or a < 0.02: return
    base = tag_img(NAMES[who], who, False); fx.paste(lay, base, x + base.width / 2, y + base.height / 2, 1.0, 0, a * (0.8 + 0.2 * g) * (1 - g))
    if g > 0.02: act = tag_img(NAMES[who], who, True); fx.paste(lay, act, x + act.width / 2, y + act.height / 2, 1.0, 0, a * g)

SHOW = (plan.get("show_title") or "").strip()
PILL = None
if SHOW:
    f = F("pill", PI["size"]); txt = SHOW.upper(); tr = PI["tracking"]
    tw = sum(f.getlength(c) + tr for c in txt) - tr; px, py = PI["pad"]
    if tw + 2 * px > PI["max_w"]: raise SystemExit(f'show title "{SHOW}" is too long for the pill: keep it under ~{int(len(SHOW) * (PI["max_w"] - 2 * px) / tw)} characters')
    w, h = int(tw + 2 * px), int(PI["size"] * 1.15 + 2 * py); m = 10
    PILL = Image.new("RGBA", (w + 2 * m, h + 2 * m), (0, 0, 0, 0)); d = ImageDraw.Draw(PILL)
    d.rounded_rectangle([m, m, m + w, m + h], PI["radius"], fill=C["pill_bg"] + (PI["bg_alpha"],), outline=C["pill_edge"] + (PI["edge_alpha"],), width=2)
    asc = f.getbbox("H"); x = m + px; y = m + py + (PI["size"] * 1.15 - (asc[1] + asc[3])) / 2
    for c in txt: d.text((x, y), c, font=f, fill=C["pill_text"] + (255,)); x += f.getlength(c) + tr

def draw_glow(lay, y0, y1, col, g):
    """coloured inset border with a soft falloff inside the panel"""
    if g < 0.02 or y1 - y0 < 20: return
    d = ImageDraw.Draw(lay); b = GL["border"]
    for k_ in range(GL["layers"], 0, -1):
        inset = b + k_ * GL["spread"]; a = int(GL["alpha"] * g * 0.28 * (1 - k_ / (GL["layers"] + 1)) ** 2)
        d.rectangle([inset, y0 + inset, W - 1 - inset, y1 - 1 - inset], outline=col + (a,), width=GL["spread"])
    d.rectangle([0, y0, W - 1, y1 - 1], outline=col + (int(GL["alpha"] * g),), width=b)

# captions: 2-4 word groups, never across a speaker change
def spk_of(w): return who_at((w["t0"] + w["t1"]) / 2) if TURNS else None
raw, cur = [], []
for w in words:
    if cur and (spk_of(w) != spk_of(cur[-1]) or w["t0"] - cur[-1]["t1"] > 0.6): raw.append(cur); cur = []
    cur.append(w)
    if len(cur) >= CA["max_words"] or w["w"].endswith((".", ",", "?", "!")): raw.append(cur); cur = []
if cur: raw.append(cur)
grp = []
for g in raw:   # fold single words into a neighbour of the same speaker when it stays within max_words
    if grp and (len(g) < CA["min_words"] or len(grp[-1]) < CA["min_words"]) and len(grp[-1]) + len(g) <= CA["max_words"] \
       and spk_of(g[0]) == spk_of(grp[-1][-1]) and g[0]["t0"] - grp[-1][-1]["t1"] < CA["join_gap"]: grp[-1] = grp[-1] + g
    else: grp.append(g)
def gtext(w): return w["w"].strip()
GROUPS = []
for g in grp:
    size = CA["size"]; f = F("cap", size); wd = f.getlength(" ".join(gtext(w) for w in g))
    if wd > CA["max_w"] * W: size = max(CA["min_size"], int(size * CA["max_w"] * W / wd))
    lines = [g]
    if F("cap", size).getlength(" ".join(gtext(w) for w in g)) > CA["max_w"] * W and len(g) > 1: lines = [g[:(len(g) + 1) // 2], g[(len(g) + 1) // 2:]]
    GROUPS.append({"w": g, "lines": lines, "size": size, "who": spk_of(g[0])})
def group_at(t):
    for k_, g in enumerate(GROUPS):
        nxt = GROUPS[k_ + 1]["w"][0]["t0"] - 0.04 if k_ + 1 < len(GROUPS) else 1e9
        if g["w"][0]["t0"] - 0.04 <= t <= min(g["w"][-1]["t1"] + 0.35, nxt): return g
CAPC = {}
def cap_word(s, size, col):
    k_ = (s, size, col)
    if k_ not in CAPC: CAPC[k_] = fx.text_img(s, F("cap", size), col, stroke=CA["stroke"], stroke_fill=C["cap_stroke"], shadow=C["cap_shadow"], glow_px=7)
    return CAPC[k_]
def draw_caption(lay, g, t, cy):
    col = SPK[g["who"] or "A"]; size = g["size"]; f = F("cap", size); sp = f.getlength(" ")
    p = fx.clamp01((t - g["w"][0]["t0"] + 0.04) / CA["pop"]); sc = CA["pop_from"] + (1 - CA["pop_from"]) * fx.back_out(p, 1.4)
    lh = size * CA["line_gap"]; y = cy - lh * (len(g["lines"]) - 1) / 2
    for line in g["lines"]:
        ims = [cap_word(gtext(w), size, col if w["t0"] - 0.03 <= t < max(w["t1"], w["t0"] + 0.12) else C["cap"]) for w in line]
        tw = sum(f.getlength(gtext(w)) for w in line) + sp * (len(line) - 1); x = W / 2 - tw * sc / 2
        for im, w in zip(ims, line):
            wl = f.getlength(gtext(w)); fx.paste(lay, im, x + wl * sc / 2, y, sc, 0, min(1.0, p * 3)); x += (wl + sp) * sc
        y += lh

# ---------------------------------------------------------------- frame
def frame_at(i, fa, fb):
    t = i / FPS; div, pw, amt = layout_at(t); ga, gb = GLOW["A"][i], GLOW["B"][i]
    lt = t / max(DUR, 1); z = ZO["stack"] + ZO["push"] * lt
    img = np.empty((H, W, 3), np.uint8)
    if div > 0: img[:div] = view(fa, "A", W, div, z)
    if div < H: img[div:] = view(fb, "B", W, H - div, z)
    stacked = 0 < div < H
    if stacked and TURNS:   # dim the listener
        for who, y0, y1, g in (("A", 0, div, ga), ("B", div, H, gb)):
            dm = LA["inactive_dim"] * (1 - g) * (1 - amt)
            if dm > 0.01: img[y0:y1] = (img[y0:y1].astype(np.float32) * (1 - dm)).astype(np.uint8)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    if TURNS:
        if div > 0: draw_glow(lay, 0, div, C["a"], ga * (1 - 0.6 * amt) if stacked else 0)
        if div < H: draw_glow(lay, div, H, C["b"], gb * (1 - 0.6 * amt) if stacked else 0)
    vis = 1 - amt
    if stacked and vis > 0.02:
        hd = LA["divider"] // 2; d.rectangle([0, div - hd, W, div + hd], fill=C["divider"] + (int(255 * vis),))
        d.rectangle([0, div - LA["divider_line"] // 2, W, div + LA["divider_line"] // 2], fill=C["divider_line"] + (int(LA["divider_line_alpha"] * vis),))
        if PILL: fx.paste(lay, PILL, W / 2, div, 1.0, 0, vis)
    if PILL and amt > 0.02: fx.paste(lay, PILL, W / 2, PI["top_y"], 1.0, 0, amt)
    # name tags: top-left of each panel; in full frame the shown speaker's tag sits above the captions
    if div > 0:
        ya = TG["top_y"] + (TG["full_y"] - TG["top_y"]) * (amt if pw == "A" else 0)
        draw_tag(lay, "A", TG["margin"], ya - TG["size"] / 2, ga if TURNS else 0, 1.0 if pw in (None, "A") else 1 - amt * 3)
    if div < H:
        yb = div + TG["below_div"] if pw != "B" else (div + TG["below_div"]) + (TG["full_y"] - div - TG["below_div"]) * amt
        if pw == "B" and amt >= 0.999: yb = TG["full_y"]
        draw_tag(lay, "B", TG["margin"], yb - TG["size"] / 2, gb if TURNS else 0, 1.0 if pw in (None, "B") else 1 - amt * 3)
    g = group_at(t)
    if g:
        who = g["who"] or "A"
        stack_y = (DIV - CA["a_above_div"]) if who == "A" else (H - CA["b_from_bottom"])
        if pw is None: cy = stack_y
        elif pw == who: cy = stack_y + (CA["full_y"] - stack_y) * amt     # rides with the growing panel
        else: cy = CA["full_y"] if amt >= 0.5 else stack_y               # listener's words during a punch (only if turns overlap it)
        draw_caption(lay, g, t, cy)
    if plan.get("progress"):
        ph = PR["h"]; d.rectangle([0, 0, W, ph], fill=C["progress_track"] + (PR["track_alpha"],))
        col = SPK[who_at(t)] if TURNS else C["neutral"]; d.rectangle([0, 0, int(W * t / DUR), ph], fill=col + (255,))
    bb = lay.getbbox()
    if not bb: return img
    x0, y0, x1, y1 = bb; img[y0:y1, x0:x1] = fx.composite(img[y0:y1, x0:x1], lay.crop(bb)); return img

# ---------------------------------------------------------------- run
if WIDE: RW = Reader(wp, WSS); get = lambda: (lambda fr: (fr, fr))(RW.next()); readers = [RW]
else:
    RA, RB = Reader(srcs["A"]["path"], srcs["A"]["ss"]), Reader(srcs["B"]["path"], srcs["B"]["ss"]); get = lambda: (RA.next(), RB.next()); readers = [RA, RB]
print(f"{DUR:.1f} s, layout {LAYOUT}, turns from {TSRC}:", [(round(a, 2), round(b, 2), w) for a, b, w in TURNS])
if LAYOUT == "active": print("shots:", [(round(a, 2), round(b, 2), w) for a, b, w in SHOTS])
if LAYOUT == "auto": print("punches:", [(round(a, 2), round(b, 2), w) for a, b, w in PUNCH])
if PREVIEW:
    want = {round(min(DUR - 0.1, 0.8), 2)} | {round((a + b) / 2, 2) for a, b, _ in TURNS} | {round(a + AU["grow"] + 0.4, 2) for a, b, _ in PUNCH} \
           | {round(a + 0.12, 2) for a, b, _ in SHOTS[1:]}
    want = sorted(x for x in want if x < DUR)
    if len(want) > 8: want = [want[int(k_ * (len(want) - 1) / 7)] for k_ in range(8)]
    WI = [min(N - 1, int(round(x * FPS))) for x in want]; shots = []
    for i in range(max(WI) + 1):
        fa, fb = get()
        if i in WI: shots.append(frame_at(i, fa, fb))
    for r in readers: r.close()
    name = plan.get("preview_name") or "preview_sheet.jpg"
    fx.sheet(shots, os.path.join(OUTD, name), 4, [f"{x:.1f}s" for x in want]); print("preview", len(shots), "frames ->", os.path.join(OUTD, name)); sys.exit()
out = fx.free_path(os.path.join(fx.out_dir(sys.argv[1]), plan["out"]))   # never overwrite: an existing name becomes _v2, _v3 ...
tmp = os.path.join(OUTD, "_video.mp4"); enc = fx.Encoder(tmp, W, H, FPS)
for i in range(N):
    fa, fb = get(); enc.write(frame_at(i, fa, fb))
enc.close()
for r in readers: r.close()
mix = fx.Mix(DUR); mix.add(mixed, 0, -1)
if plan.get("music"): mix.music(P(plan["music"]["path"]), plan["music"].get("start", 0), plan["music"].get("db", -24))
mix.mux(tmp, out, st["lufs"]); print("wrote", out)
