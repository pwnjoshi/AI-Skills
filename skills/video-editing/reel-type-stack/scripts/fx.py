"""Shared drawing, video and audio helpers for this skill's renderer (portable: Windows, macOS, Linux)."""
import json, math, os, re, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

clamp01 = lambda x: min(max(x, 0.0), 1.0)
ease_out = lambda p: 1 - (1 - clamp01(p)) ** 3
ease_io = lambda p: clamp01(p) ** 2 * (3 - 2 * clamp01(p))
def back_out(p, s=1.7): p = clamp01(p) - 1; return p * p * ((s + 1) * p + s) + 1

FONT_EXT = (".ttf", ".otf", ".ttc")
_FONT_INDEX = None
def font_dirs():
    """Where fonts are searched: $FONT_DIR, the skill's assets/fonts, then the usual OS folders."""
    skill = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    d = [os.environ.get("FONT_DIR", ""), os.path.join(skill, "assets", "fonts"),
         os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"),
         os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"),
         "/System/Library/Fonts", "/System/Library/Fonts/Supplemental", "/Library/Fonts", os.path.expanduser("~/Library/Fonts"),
         "/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts"), os.path.expanduser("~/.local/share/fonts")]
    return [x for x in d if x and os.path.isdir(x)]
def _index():
    global _FONT_INDEX
    if _FONT_INDEX is None:
        _FONT_INDEX = {}
        for d in font_dirs():
            for dp, _, fs in os.walk(d):
                for f in fs:
                    if f.lower().endswith(FONT_EXT): _FONT_INDEX.setdefault(f.lower(), os.path.join(dp, f))
    return _FONT_INDEX
# used when none of a style's fonts exist on this machine (macOS / Linux names included)
FALLBACK = {"bold": ["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "Helvetica.ttc", "NotoSans-Bold.ttf"],
            "regular": ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "Helvetica.ttc", "NotoSans-Regular.ttf"],
            "italic": ["georgiai.ttf", "Georgia Italic.ttf", "DejaVuSerif-Italic.ttf", "LiberationSerif-Italic.ttf", "Times New Roman Italic.ttf"]}
def find_font(names, kind=""):
    """First existing font from `names` (absolute paths or bare file names, case-insensitive), else a fallback."""
    idx = _index()
    for f in names:
        if os.path.isabs(f) and os.path.exists(f): return f
        hit = idx.get(os.path.basename(f).lower())
        if hit: return hit
    group = "italic" if any(x in kind.lower() for x in ("serif", "italic", "ital")) else "regular" if any(x in kind.lower() for x in ("body", "small", "regular", "sub")) else "bold"
    for f in FALLBACK[group] + FALLBACK["bold"]:
        hit = idx.get(f.lower())
        if hit: print(f"font '{kind}': none of {names} found - using {os.path.basename(hit)} (set FONT_DIR or put the font in assets/fonts/)"); return hit
    raise SystemExit(f"no font for '{kind}': install one of {names} or put a .ttf in assets/fonts/ (or set FONT_DIR)")

class Fonts:
    """Fonts(table, base): table = {kind: [font names]}. `base` is kept for compatibility; fonts are looked up everywhere."""
    def __init__(self, table, base=None): self.t, self.c, self.p = table, {}, {}
    def path(self, kind):
        if kind not in self.p: self.p[kind] = find_font(self.t[kind], kind)
        return self.p[kind]
    def __call__(self, kind, size):
        if (kind, size) not in self.c: self.c[(kind, size)] = ImageFont.truetype(self.path(kind), size)
        return self.c[(kind, size)]

def paste(layer, im, cx, cy, sc=1.0, rot=0.0, a=1.0):
    if a <= 0.01 or sc <= 0.02: return
    if abs(sc - 1) > 0.01: im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BICUBIC)
    if abs(rot) > 0.05: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if a < 0.999: im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    layer.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def text_img(text, f, fill, glow=None, glow_px=10, stroke=0, stroke_fill=(0, 0, 0), shadow=None):
    bb = f.getbbox(text); pad = glow_px * 2 + stroke + 8
    im = Image.new("RGBA", (bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad), (0, 0, 0, 0)); pos = (pad - bb[0], pad - bb[1])
    if glow or shadow:
        g = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).text(pos, text, font=f, fill=(glow or shadow) + (255 if glow else 150,), stroke_width=3, stroke_fill=(glow or shadow) + (255 if glow else 150,))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(glow_px)))
    ImageDraw.Draw(im).text(pos, text, font=f, fill=fill + (255,), stroke_width=stroke, stroke_fill=stroke_fill + (255,))
    return im

def composite(img_bgr, layer):
    a = np.asarray(layer); al = a[..., 3:4].astype(np.float32) / 255
    return (img_bgr.astype(np.float32) * (1 - al) + a[..., :3][..., ::-1] * al).astype(np.uint8)

def cover(img, W, H, cx=0.5, cy=0.5):
    h, w = img.shape[:2]; s = max(W / w, H / h)
    r = cv2.resize(img, (int(math.ceil(w * s)), int(math.ceil(h * s))), interpolation=cv2.INTER_AREA)
    x0 = int((r.shape[1] - W) * cx); y0 = int((r.shape[0] - H) * cy)
    return r[y0:y0 + H, x0:x0 + W]

def zoom(img, z, cx=None, cy=None):
    H, W = img.shape[:2]; cx = W / 2 if cx is None else cx; cy = H / 2 if cy is None else cy
    if abs(z - 1) < 1e-3: return img
    return cv2.warpAffine(img, np.float32([[z, 0, (1 - z) * cx], [0, z, (1 - z) * cy]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def duration(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True).stdout)

def read_clip(path, ss, n, W, H, fps=30, speed=1.0, cx=0.5):
    """n frames (W x H cover-crop) starting at ss seconds; holds last frame if the clip is short."""
    vf = f"setpts=PTS/{speed},fps={fps},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}:(iw-{W})*{cx}:(ih-{H})/2"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{ss:.3f}", "-i", path, "-t", f"{n / fps * speed + 0.3:.3f}", "-vf", vf, "-an",
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    fs = W * H * 3; fr = [np.frombuffer(raw, np.uint8, fs, i * fs).reshape(H, W, 3) for i in range(min(len(raw) // fs, n))]
    if not fr: raise RuntimeError("no frames from " + path)
    while len(fr) < n: fr.append(fr[-1])
    return fr

class Stream:
    """Sequential frame reader for a whole (already cut) video."""
    def __init__(self, path, W, H, fps=30):
        self.W, self.H = W, H
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={fps},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                                   "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL)   # previews stop reading early; ffmpeg's "Broken pipe" is noise
        self.last = None
    def next(self):
        b = self.p.stdout.read(self.W * self.H * 3)
        if len(b) == self.W * self.H * 3: self.last = np.frombuffer(b, np.uint8).reshape(self.H, self.W, 3)
        return self.last
    def close(self): self.p.kill()

def grab(path, t, W, H):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", "-vf",
                          f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(H, W, 3)

def join_numbers(words):
    """Whisper sometimes splits '$2,000' into '$2' + ',000' (or '4' + '.5', '90' + '%'): glue those back together."""
    out = []
    for x in words:
        if out and re.match(r"^([.,]\d|%)", x["w"]) and re.search(r"\d$", out[-1]["w"]):
            out[-1] = dict(out[-1], w=out[-1]["w"] + x["w"], t1=x["t1"])
        else: out.append(dict(x))
    return out

def transcribe(audio, cache):
    """Word timings [{"w", "t0", "t1"}] for `audio` (faster-whisper, cached in `cache`).
    Set REEL_WORDS_JSON to a JSON file ({"words": [...]} or a plain list) to use your own transcript instead."""
    own = os.environ.get("REEL_WORDS_JSON")
    if own:
        d = json.load(open(own, encoding="utf-8")); return join_numbers(d["words"] if isinstance(d, dict) else d)
    return join_numbers(_transcribe(audio, cache))
def _transcribe(audio, cache):
    key = {"src": os.path.abspath(audio), "size": os.path.getsize(audio), "mtime": round(os.path.getmtime(audio), 2)}
    if os.path.exists(cache):
        c = json.load(open(cache))
        if isinstance(c, dict) and c.get("key") == key: return c["words"]
    from faster_whisper import WhisperModel
    pcm = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", audio, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
    segs, _ = WhisperModel(os.environ.get("WHISPER_MODEL", "small.en"), device="cpu", compute_type="int8").transcribe(pcm, word_timestamps=True, language="en")
    w = [{"w": x.word.strip(), "t0": round(x.start, 3), "t1": round(x.end, 3)} for s in segs for x in s.words]
    json.dump({"key": key, "words": w}, open(cache, "w"), indent=1); return w
norm = lambda w: re.sub(r"[^a-z0-9']", "", w.lower())

class Encoder:
    def __init__(self, path, W, H, fps=30):
        self.path = path
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                                   "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    def write(self, img): self.p.stdin.write(np.ascontiguousarray(img).tobytes())
    def close(self): self.p.stdin.close(); self.p.wait()

SR = 48000
def load_audio(path, ss=0, t=None):
    """Stereo float32 at 48 kHz. A missing file gives silence plus a warning (sound effects are optional)."""
    if not os.path.exists(path):
        print(f"audio not found, skipped: {path} (run scripts/gen_sfx.py or put your own file there)"); return np.zeros((1, 2), np.float32)
    cmd = ["ffmpeg", "-v", "error", "-ss", str(ss), "-i", path] + (["-t", str(t)] if t else []) + ["-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
    a = np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.float32).reshape(-1, 2).copy()
    return a if len(a) else np.zeros((1, 2), np.float32)
class Mix:
    def __init__(self, dur): self.dur = dur; self.m = np.zeros((int(dur * SR) + SR, 2), np.float32)
    def add(self, x, t, db, normalize=True):
        i = int(max(t, 0) * SR); n = min(len(x), len(self.m) - i)
        if n > 0 and len(x): self.m[i:i + n] += x[:n] * 10 ** (db / 20) / ((np.abs(x).max() + 1e-9) if normalize else 1)
    def music(self, path, start, db, fade_in=0.3, fade_out=1.0):
        m = load_audio(path, start, self.dur)
        a, b = int(fade_in * SR), int(fade_out * SR)
        if len(m) > a + b: m[:a] *= np.linspace(0, 1, a)[:, None]; m[-b:] *= np.linspace(1, 0, b)[:, None]
        self.add(m, 0, db, normalize=False)
    def mux(self, video_tmp, out, lufs=-14):
        m = self.m[:int(self.dur * SR)]; raw = out.replace(".mp4", "_mix.f32"); m.tofile(raw)
        def measure():
            meas = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", raw, "-af",
                                   f"loudnorm=I={lufs}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
            return json.loads(meas[meas.rindex("{"):meas.rindex("}") + 1])
        M = measure()
        try: gain_db = lufs - float(M["input_i"]); over = float(M["input_tp"]) + gain_db > -1.5
        except ValueError: over = False                       # silent mix ("-inf"): nothing to do
        if over:   # linear gain would clip on sharp SFX peaks: apply the gain and soft-limit those peaks first
            y = m * 10 ** (gain_db / 20); c = 10 ** (-2.5 / 20); t = c * 0.55; a = np.abs(y); k = a > t
            y[k] = np.sign(y[k]) * (t + (c - t) * np.tanh((a[k] - t) / (c - t)))
            y.astype(np.float32).tofile(raw); M = measure()
        ln = (f"loudnorm=I={lufs}:TP=-1.5:LRA=11:measured_I={M['input_i']}:measured_TP={M['input_tp']}:measured_LRA={M['input_lra']}:"
              f"measured_thresh={M['input_thresh']}:offset={M['target_offset']}:linear=true,aresample=48000")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", raw, "-i", video_tmp, "-af", ln, "-map", "1:v", "-map", "0:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", out], check=True)
        os.remove(raw); os.remove(video_tmp)

def beats(path, start, dur):
    import librosa
    y = load_audio(path, start, dur).mean(1)
    if len(y) < SR: raise SystemExit(f"music: less than 1 s of audio from {start} s in {os.path.basename(path)} - check music.start against the song length")
    y = librosa.resample(y, orig_sr=SR, target_sr=22050)
    _, b = librosa.beat.beat_track(y=y, sr=22050, units="time")
    if len(b) < 2: raise SystemExit(f"music: no clear beat found in {os.path.basename(path)} from {start} s - pick a song or start with a steady beat")
    return [float(x) for x in b]

def sheet(frames, out, scale=3, labels=None):
    ims = [cv2.resize(f, (f.shape[1] // scale, f.shape[0] // scale)) for f in frames]
    if labels:
        for im, l in zip(ims, labels): cv2.putText(im, l, (10, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 220, 255), 3)
    cv2.imwrite(out, np.hstack(ims), [cv2.IMWRITE_JPEG_QUALITY, 86])


def free_path(path):
    """Never overwrite a finished render: if `path` exists, return the next free name_vN.ext beside it."""
    if not os.path.exists(path): return path
    root, ext = os.path.splitext(path)
    m = re.match(r"^(.*)_v(\d+)$", root)
    base, n = (m.group(1), int(m.group(2))) if m else (root, 1)
    while True:
        n += 1; cand = f"{base}_v{n}{ext}"
        if not os.path.exists(cand):
            print(f"{os.path.basename(path)} already exists - writing {os.path.basename(cand)} instead (nothing is overwritten)"); return cand


# ---------------------------------------------------------------- paths (skill folder layout)
SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # <skill>/ (this file is <skill>/scripts/fx.py)
def resolver(plan_file, root=SKILL_ROOT):
    """Path resolver for plan values: absolute paths as-is; relative ones from the plan's folder first, then the skill folder
    (so "assets/sfx/pop.wav" in style.json and "takes/a.mp4" next to the plan both work)."""
    pd = os.path.dirname(os.path.abspath(plan_file))
    def P(p):
        if not p or os.path.isabs(p): return p
        a = os.path.join(pd, p)
        return a if os.path.exists(a) else os.path.join(root, p)
    return P
def out_dir(plan_file):
    """Renders go to $REEL_OUT if set, else an out/ folder beside the plan file (never inside an installed skill)."""
    d = os.environ.get("REEL_OUT") or os.path.join(os.path.dirname(os.path.abspath(plan_file)), "out")
    os.makedirs(d, exist_ok=True); return d
