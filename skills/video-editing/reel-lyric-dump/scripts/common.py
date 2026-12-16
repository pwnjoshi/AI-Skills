"""Shared helpers: style, fonts, and shaped text rendering through ffmpeg drawtext
(HarfBuzz shaping, so Devanagari / Arabic / etc. conjuncts render correctly on every OS)."""
import hashlib, json, os, re, subprocess, sys
import numpy as np
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
ST = json.load(open(os.path.join(SKILL, 'style.json'), encoding='utf-8'))
W, H = ST['size']; FPS = ST['fps']
DEVANAGARI = re.compile(r'[ऀ-ॿ]')

def color(c):
    return tuple(ST['colors'][c]) if isinstance(c, str) else tuple(c)

def find_font(key):
    for p in ST['fonts'][key]:
        q = p if os.path.isabs(p) else os.path.join(SKILL, p)
        if os.path.exists(q): return q
    return None

def ffprobe_json(path):
    out = subprocess.check_output(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', path])
    return json.loads(out)

def _esc_path(p):
    return p.replace('\\', '/').replace(':', '\\:').replace("'", "\\'")

_cache = {}
def text_rgba(text, style, cache_dir, size=None, col=None, font_key=None):
    """RGBA numpy image of `text` tightly cropped. style: name in style.json text_styles."""
    s = ST['text_styles'][style]
    fk = font_key or s['font']
    if DEVANAGARI.search(text) and fk != 'devanagari': fk = 'devanagari'
    size = int(size or s['size']); rgb = color(col or s['color'])
    key = (text, fk, size, rgb, 'sh1')
    if key in _cache: return _cache[key]
    os.makedirs(cache_dir, exist_ok=True)
    hsh = hashlib.md5(repr(key).encode('utf-8')).hexdigest()[:12]
    png = os.path.join(cache_dir, f'txt_{hsh}.png')
    if not os.path.exists(png):
        font = find_font(fk)
        if not font: sys.exit(f'font "{fk}" not found - see style.json fonts')
        tf = os.path.join(cache_dir, f'txt_{hsh}.txt'); open(tf, 'w', encoding='utf-8').write(text)
        cw, ch = int(size * (len(text) * 0.75 + 2)), int(size * 2.2)
        hexcol = '0x%02x%02x%02x' % rgb
        vf = (f"drawtext=fontfile='{_esc_path(font)}':textfile='{os.path.basename(tf)}':fontsize={size}:"
              f"fontcolor={hexcol}:x=(w-text_w)/2:y=(h-text_h)/2:shadowcolor=black@0.45:shadowx={max(2, size // 30)}:shadowy={max(2, size // 30)}")
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=black@0.0:s={cw}x{ch},format=rgba',
                        '-vf', vf, '-frames:v', '1', os.path.basename(png)], check=True, cwd=cache_dir)
    from PIL import Image
    a = np.array(Image.open(png).convert('RGBA'))
    ys, xs = np.where(a[..., 3] > 0)
    if len(xs): a = a[max(ys.min() - 4, 0):ys.max() + 5, max(xs.min() - 4, 0):xs.max() + 5]
    _cache[key] = a
    return a

def paste_c(fr, a, cx, cy, op=1.0):
    """alpha-composite RGBA `a` centred at (cx, cy) onto RGB frame `fr` in place."""
    if op <= 0.003: return
    h, w = a.shape[:2]; x, y = int(round(cx - w / 2)), int(round(cy - h / 2))
    x0, y0 = max(x, 0), max(y, 0); x1, y1 = min(x + w, fr.shape[1]), min(y + h, fr.shape[0])
    if x1 <= x0 or y1 <= y0: return
    src = a[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32); al = src[..., 3:4] / 255.0 * op
    reg = fr[y0:y1, x0:x1].astype(np.float32)
    fr[y0:y1, x0:x1] = (reg * (1 - al) + src[..., :3] * al).astype(np.uint8)
