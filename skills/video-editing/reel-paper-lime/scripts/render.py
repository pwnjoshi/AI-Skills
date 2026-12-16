"""paper-lime renderer, driven by WORK/plan.json (see SKILL.md for the schema).

python render.py WORK/plan.json --check                       # caption/word alignment report, no render
python render.py WORK/plan.json --preview 1.2,5,9.4 --out p.jpg  # contact sheet of chosen times
python render.py WORK/plan.json --out WORK/out/v1_video.mp4    # full render (video only)
python render.py WORK/plan.json --start 23.5 --end 27 --splice WORK/out/v1_video.mp4 --out WORK/out/v2_video.mp4
    # re-render only [start,end) and splice it into the previous render (frame-exact)

Always writes WORK/events.json (segments, pop times, end card) for mix.py.
"""
import argparse, difflib, json, math, os, re, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ST = json.load(open(os.path.join(HERE, '..', 'style.json'), encoding='utf-8'))
W, H = ST['size']; FPS = ST['fps']
COL = {k: tuple(v) for k, v in ST['colors'].items() if isinstance(v[0], int)}
LIME, INK, PAPER, FAINT_P = COL['lime'], COL['ink'], COL['paper'], COL['faint_on_paper']
LIME_GRAD = tuple(tuple(c) for c in ST['colors']['lime_grad'])
GIANT_GRAD = tuple(tuple(c) for c in ST['colors']['giant_grad'])
NAMED = {'lime': LIME, 'ink': INK, 'white': (255, 255, 255), 'muted': (150, 150, 146), 'grey': (130, 130, 126),
         'olive': (60, 66, 12), 'red': (232, 48, 48), 'light': (170, 170, 165)}
def find_font(key):
    for p in ST['fonts'][key]:
        p = p if os.path.isabs(p) else os.path.join(HERE, '..', p)
        if os.path.exists(p): return p
    sys.exit(f"no {key} font found; put a .ttf at assets/fonts/{'text' if key == 'text' else 'symbols'}.ttf (see style.json fonts)")
ARIAL, SYM = find_font('text'), find_font('symbols')
CAP = ST['captions']; HEAD = ST['head']

def colr(c, default=INK):
    if c is None: return default
    return NAMED[c] if isinstance(c, str) else tuple(c)

# ---------------- drawing helpers ----------------
_fc = {}
def F(sz, path=ARIAL):
    if (path, sz) not in _fc: _fc[(path, sz)] = ImageFont.truetype(path, sz)
    return _fc[(path, sz)]
def ease(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 3
def ease_back(x):
    x = min(max(x, 0), 1); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def ramp(t, a, d): return ease((t - a) / d)

def is_sym(s): return any(ord(ch) > 0x2000 and ch not in '₹€£' for ch in s)

_tc = {}
def text_img(s, size, color, track=None, path=None, alpha=255):
    track = CAP['tracking'] if track is None else track
    path = path or (SYM if is_sym(s) and len(s) <= 2 else ARIAL)
    k = (s, size, color, track, path, alpha)
    if k in _tc: return _tc[k]
    f = F(size, path); tr = size * track; pad = int(size * 0.25)
    wdt = int(f.getlength(s) - tr * max(len(s) - 1, 0)) + 2 * pad
    asc, desc = f.getmetrics(); hh = asc + desc + 2 * pad
    im = Image.new('RGBA', (max(wdt, 2), hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, ch in enumerate(s):
        d.text((pad + f.getlength(s[:i]) - tr * i, pad), ch, font=f, fill=color + (alpha,))
    a = np.array(im); _tc[k] = a; return a

def shadow_of(a, r=18, op=0.55):
    al = a[..., 3].astype(np.float32); pad = r * 2
    al = cv2.copyMakeBorder(al, pad, pad, pad, pad, cv2.BORDER_CONSTANT, 0)
    al = cv2.GaussianBlur(al, (0, 0), r) * op
    out = np.zeros(al.shape + (4,), np.uint8); out[..., 3] = np.clip(al, 0, 255)
    return out, pad

def paste(fr, a, x, y, op=1.0, scale=1.0):
    if op <= 0.003: return
    if scale != 1.0:
        a = cv2.resize(a, (max(1, int(a.shape[1] * scale)), max(1, int(a.shape[0] * scale))), interpolation=cv2.INTER_LINEAR)
    x, y = int(round(x)), int(round(y)); h, w_ = a.shape[:2]
    x0, y0 = max(x, 0), max(y, 0); x1, y1 = min(x + w_, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0: return
    src = a[y0-y:y1-y, x0-x:x1-x].astype(np.float32)
    al = src[..., 3:4] / 255.0 * op
    reg = fr[y0:y1, x0:x1].astype(np.float32)
    fr[y0:y1, x0:x1] = (reg * (1 - al) + src[..., :3] * al).astype(np.uint8)
def paste_c(fr, a, cx, cy, op=1.0, scale=1.0):
    paste(fr, a, cx - a.shape[1] * scale / 2, cy - a.shape[0] * scale / 2, op, scale)

def rrect_img(w_, h, r, fill, alpha=255, grad=None):
    S = 3; im = Image.new('RGBA', (w_ * S, h * S), (0, 0, 0, 0))
    if grad is not None:
        gd = np.zeros((h * S, w_ * S, 4), np.uint8); c0, c1 = np.array(grad[0]), np.array(grad[1])
        ys = np.linspace(0, 1, h * S)[:, None, None]
        gd[..., :3] = (c0 * (1 - ys) + c1 * ys).astype(np.uint8); gd[..., 3] = alpha
        mask = Image.new('L', (w_ * S, h * S), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, w_ * S - 1, h * S - 1], r * S, fill=255)
        im.paste(Image.fromarray(gd), (0, 0), mask)
    else:
        ImageDraw.Draw(im).rounded_rectangle([0, 0, w_ * S - 1, h * S - 1], r * S, fill=fill + (alpha,))
    return np.array(im.resize((w_, h), Image.LANCZOS))

def over(base, a, x, y):
    h, w_ = a.shape[:2]; reg = base[y:y+h, x:x+w_].astype(np.float32); al = a[..., 3:4] / 255.0
    base[y:y+h, x:x+w_] = np.concatenate([reg[..., :3] * (1 - al) + a[..., :3] * al, reg[..., 3:4] * (1 - al) + a[..., 3:4]], -1).astype(np.uint8)

def card(w_, h, items, fill=(18, 18, 18), alpha=235, grad=None, r=26, shadow=True):
    S = 40 if shadow else 0
    base = np.zeros((h + 2 * S, w_ + 2 * S, 4), np.uint8)
    if shadow:
        sh, pad = shadow_of(rrect_img(w_, h, r, (0, 0, 0), 150), 16, 0.5)
        sh = sh[pad - S:pad - S + h + 2 * S, pad - S:pad - S + w_ + 2 * S]; base[:sh.shape[0], :sh.shape[1]] = sh
    over(base, rrect_img(w_, h, r, fill, alpha, grad=grad), S, S)
    for im, x, y in items: over(base, im, S + int(x), S + int(y))
    return base

def check_badge(sz, bg=LIME, fg=INK):
    S = 4; im = Image.new('RGBA', (sz * S, sz * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse([0, 0, sz * S - 1, sz * S - 1], fill=bg + (255,))
    d.line([(sz * S * .28, sz * S * .52), (sz * S * .44, sz * S * .67), (sz * S * .73, sz * S * .35)], fill=fg + (255,), width=int(sz * S * .1), joint='curve')
    return np.array(im.resize((sz, sz), Image.LANCZOS))
def x_badge(sz):
    S = 4; im = Image.new('RGBA', (sz * S, sz * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse([0, 0, sz * S - 1, sz * S - 1], outline=(150, 150, 146, 255), width=int(sz * S * .07))
    for a, b in [((.32, .32), (.68, .68)), ((.68, .32), (.32, .68))]:
        d.line([(sz * S * a[0], sz * S * a[1]), (sz * S * b[0], sz * S * b[1])], fill=(150, 150, 146, 255), width=int(sz * S * .08))
    return np.array(im.resize((sz, sz), Image.LANCZOS))

def grad_text(s, size, c0=GIANT_GRAD[0], c1=GIANT_GRAD[1], track=0.05):
    a = text_img(s, size, (255, 255, 255), track).copy()
    xs = np.linspace(0, 1, a.shape[1])[None, :, None] ** 0.9
    a[..., :3] = (np.array(c0) * (1 - xs) + np.array(c1) * xs).astype(np.uint8)
    return a

_cache = {}
def C(key, fn):
    if key not in _cache: _cache[key] = fn()
    return _cache[key]

# ---------------- backgrounds / looks ----------------
yy = np.linspace(0, 1, H)[:, None, None]
SHADE = np.clip((yy - 0.52) / 0.48, 0, 1) ** 1.3 * HEAD['bottom_shade'] + np.clip((0.16 - yy) / 0.16, 0, 1) * 0.18
xx = np.linspace(-1, 1, W)[None, :, None]; VIG = 1 - 0.22 * np.clip((xx ** 2 + ((yy - 0.45) * 2) ** 2) - 0.35, 0, 1)
def head_look(fr):
    f = fr.astype(np.float32) * VIG; f = f * (1 - SHADE) + np.array([8, 8, 12]) * SHADE
    return np.clip(f, 0, 255).astype(np.uint8)
def blur(fr, amt):
    if amt < 0.5: return fr
    sm = cv2.GaussianBlur(cv2.resize(fr, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), amt / 4)
    return cv2.resize(sm, (W, H), interpolation=cv2.INTER_LINEAR)
def zoom(fr, s, cx=540, cy=900):
    if abs(s - 1) < 1e-4: return fr
    M = np.float32([[s, 0, cx - s * cx], [0, s, cy - s * cy]])
    return cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

NOISE = np.random.default_rng(3).normal(0, 2.2, (H, W, 1)).astype(np.float32)
def paper_bg(col=PAPER): return np.clip(np.array(col, np.float32)[None, None] + NOISE, 0, 255).astype(np.uint8)
PAPER_BG = paper_bg()
def grid_bg():
    g = paper_bg((250, 250, 247)).copy()
    for gx in range(90, W, 180): cv2.line(g, (gx, 0), (gx, H), (226, 226, 222), 2, cv2.LINE_AA)
    for gy in range(60, H, 180): cv2.line(g, (0, gy), (W, gy), (226, 226, 222), 2, cv2.LINE_AA)
    return g
def blob_bg(t):
    bg = np.full((H // 4, W // 4, 3), (250, 250, 246), np.float32); Y, X = np.mgrid[0:H // 4, 0:W // 4]
    for (bx, by, r, ph) in [(0.05, 0.12, 0.42, 0), (0.95, 0.86, 0.46, 1.7)]:
        cx = (bx + 0.03 * math.sin(t * 0.9 + ph)) * W / 4; cy = (by + 0.02 * math.cos(t * 0.7 + ph)) * H / 4
        a = np.clip(1 - np.sqrt((X - cx) ** 2 + (Y - cy) ** 2) / (r * W / 4), 0, 1) ** 1.6
        bg = bg * (1 - a[..., None]) + np.array(LIME, np.float32) * a[..., None]
    return np.clip(cv2.resize(bg, (W, H), interpolation=cv2.INTER_CUBIC) + NOISE, 0, 255).astype(np.uint8)
def corner_bg():
    bg = PAPER_BG.astype(np.float32).copy(); Y, X = np.mgrid[0:H, 0:W]
    for cx, cy, r, a in [(940, 1500, 620, 0.55), (120, 260, 420, 0.35)]:
        al = (np.clip(1 - np.sqrt((X - cx) ** 2 + (Y - cy) ** 2) / r, 0, 1) ** 1.8 * a)[..., None]
        bg = bg * (1 - al) + np.array(LIME, np.float32) * al
    return np.clip(bg, 0, 255).astype(np.uint8)
def background(name, t):
    if name == 'blob': return blob_bg(t)
    if name == 'grid': return C('grid', grid_bg).copy()
    if name == 'corner': return C('corner', corner_bg).copy()
    return PAPER_BG.copy()

def rr_path(x, y, w_, h, r, n=14):
    pts = []
    for (cx, cy, a0) in [(x + w_ - r, y + r, -90), (x + w_ - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)]:
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n); pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    pts.append(pts[0]); return np.array(pts, np.float32)
def draw_path(fr, pts, frac, col=INK, th=3):
    if frac <= 0: return
    seg = np.sqrt(((pts[1:] - pts[:-1]) ** 2).sum(1)); target = seg.sum() * min(frac, 1); acc = 0; out = [pts[0]]
    for i, s in enumerate(seg):
        if acc + s >= target: out.append(pts[i] + (pts[i+1] - pts[i]) * (target - acc) / max(s, 1e-6)); break
        acc += s; out.append(pts[i+1])
    cv2.polylines(fr, [np.round(np.array(out) * 8).astype(np.int32)], False, col, th, cv2.LINE_AA, shift=3)
def fill_rr(fr, x, y, w_, h, r, col, op):
    if op > 0: paste(fr, rrect_img(int(w_), int(h), int(r), col, 255), x, y, op)
def hline(fr, x, y, w_, frac, col=(200, 200, 196), th=8):
    if frac > 0: cv2.line(fr, (int(x), int(y)), (int(x + w_ * min(frac, 1)), int(y)), col, th, cv2.LINE_AA)

# ---------------- plan loading ----------------
def norm(s): return re.sub(r'[^a-z0-9]', '', s.lower())

class Reel:
    def __init__(self, plan_path):
        self.plan_path = os.path.abspath(plan_path); self.dir = os.path.dirname(self.plan_path)
        P = self.P = json.load(open(plan_path, encoding='utf-8'))
        self.tl = json.load(open(self.path(P.get('timeline', 'timeline.json')), encoding='utf-8'))
        self.takes = self.tl['takes']; self.base_end = self.takes[-1][1]
        self.align()
        self.end_start = self.base_end - 0.30 if P.get('end_card') else self.base_end
        self.total = self.end_start + 2.0 if P.get('end_card') else self.base_end
        self.build_segments()
        self.pops = []; self.collect_pops()

    def path(self, p): return p if os.path.isabs(p) else os.path.join(self.dir, p)

    # --- captions <-> whisper words ---
    def align(self):
        words = [w for w in self.tl['words'] if norm(w[0])]
        wn = [norm(w[0]) for w in words]
        self.chunks = []; flat = []
        for k, c in enumerate(self.P['chunks']):
            sw = c.get('small', '').split(); bw = c.get('big', '').replace('|', ' ').split()
            self.chunks.append(dict(sw=sw, bw=bw, big=c.get('big', ''), hide=c.get('hide', False), pill=c.get('pill', False)))
            flat += [(k, j, x) for j, x in enumerate(sw + bw)]
        pn = [norm(x[2]) for x in flat]; tm = [None] * len(pn); self.unmatched = []
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, pn, wn, autojunk=False).get_opcodes():
            if op == 'equal' or (op == 'replace' and i2 - i1 == j2 - j1):
                for d in range(i2 - i1): tm[i1 + d] = (words[j1 + d][1], words[j1 + d][2])
                if op == 'replace': self.unmatched += [(flat[i1 + d][2], words[j1 + d][0]) for d in range(i2 - i1)]
            elif op == 'replace':  # e.g. "alone" vs "a loan", "$2,000" vs "$2" ",000": spread the span
                s0, s1 = words[j1][1], words[j2 - 1][2]; n = i2 - i1
                for d in range(n): tm[i1 + d] = (s0 + (s1 - s0) * d / n, s0 + (s1 - s0) * (d + 1) / n)
                self.unmatched.append((' '.join(x[2] for x in flat[i1:i2]), ' '.join(w[0] for w in words[j1:j2])))
            elif op == 'delete':
                self.unmatched.append((' '.join(x[2] for x in flat[i1:i2]), '<not heard>'))
            elif op == 'insert':
                self.unmatched.append(('<not in plan>', ' '.join(w[0] for w in words[j1:j2])))
        known = [i for i, x in enumerate(tm) if x]
        for i in range(len(tm)):  # interpolate words whisper did not hear
            if tm[i] is None:
                lo = max([k for k in known if k < i], default=None); hi = min([k for k in known if k > i], default=None)
                if lo is None: tm[i] = (tm[hi][0] - 0.3, tm[hi][0] - 0.05)
                elif hi is None: tm[i] = (tm[lo][1] + 0.05, tm[lo][1] + 0.3)
                else:
                    f = (i - lo) / (hi - lo); s = tm[lo][1] + (tm[hi][0] - tm[lo][1]) * f; tm[i] = (s, s + 0.2)
        for (k, j, x), t in zip(flat, tm): self.chunks[k].setdefault('tt', []).append([x, t[0], t[1]])
        for k, c in enumerate(self.chunks):
            c['s'] = c['tt'][0][1]; c['e'] = c['tt'][-1][2]
        for k, c in enumerate(self.chunks):
            nxt = self.chunks[k + 1]['s'] if k + 1 < len(self.chunks) else self.base_end
            c['end'] = min(nxt, c['e'] + 0.7)

    def at(self, spec, a=0.0):
        """'k:j' -> start of word j in chunk k (small+big words counted together); optional '+0.2'/'-0.05'.
        number -> seconds after scene start a. None -> a."""
        if spec is None: return a
        if isinstance(spec, (int, float)): return a + spec
        m = re.fullmatch(r'\s*(\d+):(\d+)\s*([+-]\s*[\d.]+)?\s*', spec)
        if not m: raise ValueError(f'bad anchor {spec!r}')
        t = self.chunks[int(m.group(1))]['tt'][int(m.group(2))][1]
        return t + (float(m.group(3).replace(' ', '')) if m.group(3) else 0)

    def build_segments(self):
        sc = self.P['scenes']
        if len(sc) != len(self.takes):
            sys.exit(f'plan has {len(sc)} scenes but timeline has {len(self.takes)} takes (one scene per take)')
        segs = []
        for si, (spec, (a, b)) in enumerate(zip(sc, self.takes)):
            parts = [(a, spec)] + [(self.at(s['at']), s) for s in spec.get('then', [])]
            for n, (pa, ps) in enumerate(parts):
                pb = parts[n + 1][0] if n + 1 < len(parts) else b
                segs.append(dict(a=pa, b=pb, spec=ps, kind=ps.get('kind', 'head'), si=si, hi=0))
        h = 0
        for s in segs:
            if s['kind'] == 'head': s['hi'] = h; h += 1
        self.segs = segs

    def seg_at(self, t):
        for s in self.segs:
            if s['a'] <= t < s['b']: return s
        return self.segs[-1]

    def collect_pops(self):
        for s in self.segs:
            sp = s['spec']; a = s['a']
            for o in sp.get('overlays', []): self.pops.append(self.at(o.get('at'), a))
            if sp.get('type') == 'rows':
                for n, r in enumerate(sp['rows']):
                    if n: self.pops.append(self.at(r.get('at'), a + 0.05))
            if sp.get('type') == 'document' and sp.get('stamp'): self.pops.append(self.at(sp.get('stamp_at'), a))
        self.pops.sort()

    def events(self):
        return dict(total=self.total, end_start=self.end_start if self.P.get('end_card') else None,
                    takes=self.takes, segments=[dict(a=s['a'], b=s['b'], kind=s['kind']) for s in self.segs], pops=self.pops)

# ---------------- captions ----------------
def wrap(words, size, maxw, track=0.045):
    f = F(size); lines = [[]]
    for wd in words:
        if lines[-1] and f.getlength(' '.join(lines[-1] + [wd])) * (1 - track * 0.5) > maxw: lines.append([wd])
        else: lines[-1].append(wd)
    return lines

def draw_caption(R, fr, t, paper):
    base_y = CAP['anchor_y']; sm_size = CAP['small_size']
    big_size = CAP['big_size_paper'] if paper else CAP['big_size_head']
    for c in R.chunks:
        if not (c['s'] - 0.02 <= t < c['end']) or c['hide']: continue
        sw = c['sw']; ns = len(sw)
        if sw:
            lines = wrap(sw, sm_size, CAP['max_width_small']); idx = 0
            ly = base_y - 12 - len(lines) * 58
            for ln in lines:
                imgs = []
                for wd in ln:
                    spoken = c['tt'][idx][1] <= t + 0.02; idx += 1
                    if paper: imgs.append(text_img(wd, sm_size, INK if spoken else FAINT_P))
                    else: imgs.append(text_img(wd, sm_size, (255, 255, 255), alpha=255 if spoken else CAP['future_word_alpha_head']))
                pd0 = int(sm_size * 0.25); gap = sm_size * 0.26
                x = 540 - (sum(i.shape[1] - 2 * pd0 for i in imgs) + (len(imgs) - 1) * gap) / 2 - pd0
                for im in imgs:
                    if not paper:
                        sh, pd = shadow_of(im, 10, 0.45); paste(fr, sh, x - pd, ly - pd)
                    paste(fr, im, x, ly); x += im.shape[1] - 2 * pd0 + gap
                ly += 58
        if c['bw']:
            t0 = c['tt'][ns][1] - 0.03
            if t < t0: continue
            a = ramp(t, t0, 0.22); dy = (1 - a) * 26
            lines = [p.split() for p in c['big'].split('|')] if '|' in c['big'] else wrap(c['bw'], big_size, CAP['max_width_big'], 0.06)
            ly = base_y
            for ln in lines:
                s = ' '.join(ln)
                if c['pill']:
                    im = text_img(s, big_size, INK, 0.06)
                    pill = rrect_img(im.shape[1] + 10, int(big_size * 1.12), int(big_size * 0.3), LIME, 255, grad=LIME_GRAD)
                    paste_c(fr, pill, 540, ly + 8 + im.shape[0] / 2, a)
                elif paper: im = text_img(s, big_size, INK, 0.06)
                else:
                    im = text_img(s, big_size, LIME, 0.06)
                    sh, pd = shadow_of(im, 16, 0.6); paste(fr, sh, 540 - im.shape[1] / 2 - pd, ly + dy - pd, a)
                paste(fr, im, 540 - im.shape[1] / 2, ly + dy, a)
                ly += int(big_size * 1.0)

# ---------------- head overlays ----------------
def pop(fr, img, cx, cy, t, t0, t_out=None):
    if t < t0: return
    a = ramp(t, t0, 0.18); s = 0.82 + 0.18 * ease_back((t - t0) / 0.32)
    if t_out is not None and t > t_out - 0.15: a *= max(0, (t_out - t) / 0.15)
    paste_c(fr, img, cx, cy, a, s)

def make_card(o):
    """o: {lines:[{text,size,color}], theme:'dark'|'lime', check:bool, pad:28}"""
    lime = o.get('theme', 'dark') == 'lime'; pad = o.get('pad', 28)
    items = []; y = pad - 6; wmax = 0
    for ln in o['lines']:
        size = ln.get('size', 48)
        im = text_img(ln['text'], size, colr(ln.get('color'), INK if lime else (255, 255, 255)), ln.get('track', 0.05 if size >= 48 else 0.02))
        pd = int(size * 0.25); items.append((im, pad - pd, y - pd)); y += int(size * 1.18); wmax = max(wmax, im.shape[1] - 2 * pd)
    w_ = wmax + 2 * pad; h = y + pad - 6
    if o.get('icon'):  # symbol on the left, e.g. "↗"
        isz = o['lines'][0].get('size', 48) + 4; ic = text_img(o['icon'], isz, INK if lime else LIME, 0, SYM)
        shift = ic.shape[1] - int(isz * 0.5) + 6
        items = [(im, x + shift, yy) for im, x, yy in items] + [(ic, pad - int(isz * 0.25), pad - 6 - int(isz * 0.25))]
        w_ += shift
    if o.get('check'):
        items.append((check_badge(46, INK, LIME) if lime else check_badge(46), w_ - 10, pad - 6)); w_ += 56
    w_ = max(w_, o.get('min_w', 0))
    if lime: return card(w_, h, items, grad=LIME_GRAD, r=o.get('r', 26))
    return card(w_, h, items, fill=(16, 16, 16), alpha=238, r=o.get('r', 26))

def make_live(o):
    pill = rrect_img(150, 52, 26, NAMED['red'])
    items = [(pill, 36, 30), (text_img(o.get('badge', 'LIVE'), 32, (255, 255, 255), 0.02), 84, 26),
             (text_img(o['title'], 70, (255, 255, 255), 0.05), 26, 92)]
    if o.get('sub'): items.append((text_img(o['sub'], 34, LIME, 0.02), 34, 182))
    w_ = max(660, text_img(o['title'], 70, (255, 255, 255), 0.05).shape[1] + 40)
    return card(w_, 250, items, fill=(16, 16, 16), alpha=242, r=34)
def make_sticker(text):
    im = Image.fromarray(card(200, 96, [(text_img(text, 62, INK, 0.04), 22, 4)], grad=((240, 252, 80), (205, 225, 20)), r=22))
    return np.array(im.rotate(12, resample=Image.BICUBIC, expand=True))

def live_fx(fr, t, t0, t_out, o, key):
    if t < t0: return
    fade = 1.0 if t < t_out - 0.15 else max(0, (t_out - t) / 0.15)
    cx, cy = o.get('x', 540), o.get('y', 300); cardim = C(key, lambda: make_live(o))
    cw, ch = cardim.shape[1] - 80, cardim.shape[0] - 80
    for k in range(2):  # pulsing lime rings
        if t - t0 < k * 0.5: continue
        ph = ((t - t0) / 1.0 + k * 0.5) % 1.0; ww, hh = int(cw + 140 * ph), int(ch + 140 * ph)
        ring = np.zeros((H, W, 3), np.uint8); x0, y0 = cx - ww // 2, cy - hh // 2
        cv2.rectangle(ring, (x0, y0), (x0 + ww, y0 + hh), LIME, 5, cv2.LINE_AA)
        al = (1 - ph) * 0.55 * fade; m = ring.any(2); fr[m] = (fr[m] * (1 - al) + ring[m] * al).astype(np.uint8)
    pop(fr, cardim, cx, cy, t, t0, t_out)
    if t > t0 + 0.15:  # pulsing dot in the LIVE pill
        pu = 0.55 + 0.45 * math.sin((t - t0) * 9); sc = 0.82 + 0.18 * ease_back((t - t0) / 0.32)
        dx, dy = (36 + 22 - cw / 2) * sc, (30 + 26 - ch / 2) * sc
        paste_c(fr, C('wdot', lambda: rrect_img(20, 20, 10, (255, 255, 255))), cx + dx, cy + dy, pu * fade)
    if o.get('sticker'):
        tf = t0 + 0.35
        if t > tf:
            sc = 1.6 - 0.6 * ease_back((t - tf) / 0.3)
            paste_c(fr, C(key + 'st', lambda: make_sticker(o['sticker'])), cx + cw / 2 - 30, cy - ch / 2 + 5, ramp(t, tf, 0.1) * fade, sc)

def draw_overlays(R, fr, t, seg, t_out):
    for n, o in enumerate(seg['spec'].get('overlays', [])):
        t0 = R.at(o.get('at'), seg['a']); key = f"ov{seg['si']}_{seg['a']:.2f}_{n}"
        typ = o.get('type', 'card')
        if typ == 'card': pop(fr, C(key, lambda: make_card(o)), o.get('x', 540), o.get('y', 300), t, t0, t_out)
        elif typ == 'text':
            if t > t0:
                im = text_img(o['text'], o.get('size', 64), colr(o.get('color'), (255, 255, 255)), 0)
                paste_c(fr, im, o.get('x', 540), o.get('y', 300), ramp(t, t0, 0.2) * (1 if t < t_out - 0.15 else max(0, (t_out - t) / 0.15)))
        elif typ == 'live': live_fx(fr, t, t0 - 0.05, t_out, o, key)

# ---------------- paper scenes ----------------
def facecard(fr, base, t, a, o):
    if base is None: return
    y0 = o.get('crop_y', 330); crop = base[y0:y0 + 960, 60:1020]
    s = 470 + 18 * ease((t - a) / 4.0)
    im = cv2.resize(crop, (int(s), int(s)), interpolation=cv2.INTER_AREA)
    rgba = np.dstack([im, rrect_img(int(s), int(s), 30, (0, 0, 0))[..., 3]])
    sh, pd = shadow_of(rgba, 22, 0.35); k = ease((t - a) / 0.35)
    paste_c(fr, sh, 540, 720 + 12, k); paste_c(fr, rgba, 540, 720 + (1 - k) * 40, k)

def scene_giant(R, fr, t, a, o, key):
    pre, word, post = o.get('pre'), o['word'], o.get('post')
    if pre and t > R.at(pre.get('at'), a) - 0.03:
        q = ramp(t, R.at(pre.get('at'), a) - 0.03, 0.2)
        paste_c(fr, text_img(pre['text'], pre.get('size', 60), INK, 0.05), 540, 640 + (1 - q) * 20, q)
    tw = R.at(word.get('at'), a) - 0.03
    if t > tw:
        size = word.get('size') or min(330, int(330 * 900 / max(1, text_img(word['text'], 330, INK, 0.05).shape[1])))
        g = C(key + 'g', lambda: grad_text(word['text'], size)); lt = t - tw
        k = ease(lt / 0.5); s = 1.18 - 0.18 * ease(lt / 1.4)
        paste_c(fr, g, 540 + (1 - k) * 220, 860, k, s)
    if post and t > R.at(post.get('at'), a) - 0.03:
        q = ramp(t, R.at(post.get('at'), a) - 0.03, 0.2)
        paste_c(fr, text_img(post['text'], post.get('size', 84), INK, 0.05), 540, 1110 + (1 - q) * 22, q)

def scene_rows(R, fr, t, a, o):
    rows = o['rows']; n = len(rows); y0 = o.get('y', 470 + (3 - n) * 85)
    for i, r in enumerate(rows):
        t0 = R.at(r.get('at'), a + 0.05) - (0.05 if r.get('at') else 0)
        if t < t0: continue
        q = ease((t - t0) / 0.3); y = y0 + i * 170; strike = r.get('strike', False)
        muted = (150, 150, 146)
        fill_rr(fr, 150, y, 780, 130, 26, (250, 250, 248), q)
        draw_path(fr, rr_path(150, y, 780, 130, 26), (t - t0) / 0.4, muted if strike else INK, 3)
        mark = r.get('mark')
        if mark == 'check': paste(fr, C('chk', lambda: check_badge(64)), 186, y + 33, q)
        elif mark == 'x': paste(fr, C('xb', lambda: x_badge(64)), 186, y + 33, q)
        elif r.get('icon'): paste(fr, text_img(r['icon'], 54, INK, 0, SYM), 186, y + 22, q)
        ti = text_img(r['text'], r.get('size', 46), muted if strike else INK, 0.04)
        tx = 276 if mark else 262; paste(fr, ti, tx, y + 30, q)
        if strike: hline(fr, tx + 10, y + 68, ti.shape[1] - 40, (t - t0 - 0.25) / 0.3, muted, 5)
        if r.get('right'):
            ri = text_img(r['right'], 44, (130, 130, 126), 0.04); paste(fr, ri, 900 - ri.shape[1], y + 30, q)

def scene_badge(R, fr, t, a, o):
    lt = t - a; x, y, w_, h = 330, 380, 420, 560
    draw_path(fr, np.array([(470, 120), (520, 380)], np.float32), lt / 0.35, (120, 120, 116), 3)
    draw_path(fr, np.array([(610, 120), (560, 380)], np.float32), lt / 0.35, (120, 120, 116), 3)
    fill_rr(fr, x, y, w_, h, 34, (250, 250, 248), ease(lt / 0.4)); draw_path(fr, rr_path(x, y, w_, h, 34), lt / 0.55)
    fill_rr(fr, 500, 402, 80, 14, 7, (60, 60, 58), ease((lt - 0.3) / 0.2))
    cv2.circle(fr, (540, 540), int(60 * ease((lt - 0.25) / 0.3)) + 1, (200, 200, 196), 3, cv2.LINE_AA)
    hline(fr, 420, 640, 240, (lt - 0.4) / 0.3); hline(fr, 450, 672, 180, (lt - 0.5) / 0.3)
    t0 = R.at(o.get('at'), a + 0.3) - 0.05
    if t > t0:
        val = o['value']; step = 10 if val >= 1000 else 1
        v = int(round(val * ease((t - t0) / 0.7) / step) * step)
        s = f"{o.get('prefix', '')}{v:,}{o.get('suffix', '')}"
        im = text_img(s, 108, INK, 0.05)
        if im.shape[1] > 400: im = text_img(s, int(108 * 400 / im.shape[1]), INK, 0.05)
        paste_c(fr, im, 540, 800, ramp(t, t0, 0.12))

def stamp_img(text):
    ti = text_img(text, 72, INK, 0.04); w_ = ti.shape[1] + 150
    c = card(w_, 140, [(check_badge(86, INK, LIME), 26, 27), (ti, 124, 14)], grad=((240, 252, 80), (200, 222, 18)), r=28)
    return np.array(Image.fromarray(c).rotate(-7, resample=Image.BICUBIC, expand=True))

def scene_document(R, fr, t, a, b, o, key):
    x, y, w_, h = 250, 250, 580, 800; lt = t - a; k = ease(lt / 0.35); oy = (1 - k) * 60
    paste(fr, C('sheet2', lambda: card(w_, h, [], fill=(236, 236, 230), alpha=255, r=30)), x + 34 - 40, y - 26 - 40 + oy, k)
    paste(fr, C('sheet1', lambda: card(w_, h, [], fill=(253, 253, 251), alpha=255, r=30)), x - 40, y - 40 + oy, k)
    def P(im, px, py): paste(fr, im, x + px, y + py + oy, k)
    P(C('logo', lambda: rrect_img(56, 56, 14, LIME)), 44, 44)
    P(text_img(o.get('title', 'Application'), 34, INK, 0.03), 118, 36)
    if o.get('subtitle'): P(text_img(o['subtitle'], 26, (130, 130, 126), 0.02), 120, 78)
    cv2.line(fr, (x + 44, int(y + 140 + oy)), (x + w_ - 44, int(y + 140 + oy)), (225, 225, 220), 2, cv2.LINE_AA)
    fields = o.get('fields', [{'label': 'About me', 'lines': [420, 470, 300]}, {'label': 'Why me', 'lines': [440, 380, 460, 250]}])
    tw0 = R.at(o.get('type_from'), a + 0.2); tw1 = R.at(o.get('type_to'), b - 0.8)
    yy_ = 170; n_all = sum(len(f['lines']) for f in fields); idx = 0; line_y = []
    for f in fields:
        P(text_img(f['label'], 26, (130, 130, 126), 0.02), 44, yy_); yy_ += 52
        for lw in f['lines']:
            st = tw0 + (tw1 - tw0) * idx / n_all; idx += 1; pr = min(max((t - st) / 0.32, 0), 1); line_y.append(yy_)
            if pr > 0:
                hline(fr, x + 50, y + yy_ + 12 + oy, lw, pr, (60, 60, 58), 9)
                if 0 < pr < 1: fill_rr(fr, x + 50 + lw * pr + 8, y + yy_ - 6 + oy, 6, 36, 3, INK, 1.0)
            else: hline(fr, x + 50, y + yy_ + 12 + oy, lw, 1, (232, 232, 228), 9)
            yy_ += 40
        yy_ += 30
    hl = o.get('highlight')
    if hl:
        th = R.at(hl.get('at'), a) - 0.05; ly = line_y[hl.get('line', len(line_y) - 3)]
        if t > th:
            hw = 460 * ease((t - th) / 0.35); m = np.zeros_like(fr)
            cv2.rectangle(m, (x + 40, int(y + ly - 4 + oy)), (int(x + 40 + hw), int(y + ly + 30 + oy)), LIME, -1)
            mm = m.any(2); fr[mm] = (fr[mm] * 0.45 + m[mm] * 0.55).astype(np.uint8)
    if o.get('stamp'):
        t0 = min(R.at(o.get('stamp_at'), b - 0.6) - 0.06, b - 0.6)
        if t > t0:
            q = ease((t - t0) / 0.12); sc = 1.7 - 0.7 * ease_back((t - t0) / 0.28)
            paste_c(fr, C(key + 'stamp', lambda: stamp_img(o['stamp'])), x + w_ / 2, y + h - 150, q, sc)

def paper_frame(R, seg, t, base):
    o = seg['spec']; a, b = seg['a'], seg['b']; typ = o.get('type'); key = f"p{seg['si']}_{a:.2f}"
    default_bg = {'giant': 'blob', 'facecard': 'grid', 'document': 'corner'}.get(typ, 'paper')
    fr = background(o.get('bg', default_bg), t)
    if typ == 'facecard': facecard(fr, base, t, a, o)
    elif typ == 'giant': scene_giant(R, fr, t, a, o, key)
    elif typ == 'rows': scene_rows(R, fr, t, a, o)
    elif typ == 'badge_counter': scene_badge(R, fr, t, a, o)
    elif typ == 'document': scene_document(R, fr, t, a, b, o, key)
    return fr

def end_card(R, t):
    o = R.P['end_card']; lt = t - R.end_start; fr = blob_bg(t); q = ease(lt / 0.5)
    if o.get('pre'): paste_c(fr, text_img(o['pre'], 64, INK, 0.05), 540, 790 + (1 - q) * 30, q)
    g = C('endtitle', lambda: grad_text(o['title'], o.get('size', 170), (40, 42, 6), (150, 168, 10)))
    if g.shape[1] > 1000: g = C('endtitle2', lambda: grad_text(o['title'], int(o.get('size', 170) * 1000 / g.shape[1]), (40, 42, 6), (150, 168, 10)))
    q2 = ease((lt - 0.12) / 0.5); paste_c(fr, g, 540, 930 + (1 - q2) * 30, q2)
    if o.get('sub'):
        q3 = ease((lt - 0.45) / 0.5); paste_c(fr, text_img(o['sub'], 42, (90, 90, 86), 0.03), 540, 1090, q3)
    return fr

# ---------------- frame ----------------
def frame_at(R, t, base):
    if R.P.get('end_card') and t >= R.end_start:
        ec = end_card(R, t); k = ease((t - R.end_start) / 0.25)
        if base is not None and k < 1: return (blur(head_look(zoom(base, 1.05)), 30 * k) * (1 - k) + ec * k).astype(np.uint8)
        return ec
    seg = R.seg_at(t)
    if seg['kind'] == 'paper':
        fr = paper_frame(R, seg, t, base); draw_caption(R, fr, t, True); return fr
    a, b = seg['a'], seg['b']; lt = t - a; dur = max(b - a, 0.1)
    z0 = 1.0 if seg['hi'] % 2 == 0 else HEAD['alt_framing_zoom']
    fr = head_look(zoom(base, z0 + HEAD['push_in'] * ease(lt / dur * 0.9 + 0.05)))
    bl = HEAD['blur_px'] * (1 - ease(lt / HEAD['blur_in_s'])) if lt < HEAD['blur_in_s'] else 0
    i = R.segs.index(seg)
    if i + 1 < len(R.segs) and R.segs[i + 1]['kind'] == 'head' and b - t < 0.12:
        bl = max(bl, HEAD['blur_px'] * ease((0.12 - (b - t)) / 0.12))
    fr = blur(fr, bl)
    t_out = min(b, R.end_start) if i + 1 < len(R.segs) else R.end_start
    draw_overlays(R, fr, t, seg, t_out)
    draw_caption(R, fr, t, False)
    return fr

def base_reader(path):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=10 ** 8)
    while True:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3: break
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3).copy()
    while True: yield None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('plan'); ap.add_argument('--out'); ap.add_argument('--check', action='store_true')
    ap.add_argument('--preview'); ap.add_argument('--start', type=float, default=0.0); ap.add_argument('--end', type=float)
    ap.add_argument('--splice', help='previous full render; the new [start,end) replaces that range')
    a = ap.parse_args()
    R = Reel(a.plan)
    json.dump(R.events(), open(os.path.join(R.dir, 'events.json'), 'w'), indent=1)
    if a.check:
        for k, c in enumerate(R.chunks):
            print(f"{k:2d} {c['s']:6.2f}-{c['end']:6.2f} {'(hidden) ' if c['hide'] else ''}" + ' '.join(f"{x[0]}@{x[1]:.2f}" for x in c['tt']))
        print('\nplan vs whisper differences (check these are only spelling/splits, not missing speech):')
        for p_, w_ in R.unmatched: print(f'  plan: {p_!r:40} heard: {w_!r}')
        print(f'\nsegments: ' + ' '.join(f"{s['kind'][0].upper()}{s['a']:.1f}" for s in R.segs) + f'  total {R.total:.2f}s')
        nh = sum(s['b'] - s['a'] for s in R.segs if s['kind'] == 'head'); print(f'head share {nh / R.base_end:.0%}')
        return
    base_path = R.path(R.P.get('base', 'base.mov'))
    if a.preview:
        want = sorted(float(x) for x in a.preview.split(',')); out = []; rd = base_reader(base_path)
        for n in range(int(R.total * FPS) + 1):
            base = next(rd); t = n / FPS
            while want and t >= want[0] - 1e-6: want.pop(0); out.append(frame_at(R, t, base))
            if not want: break
        tiles = [cv2.resize(f, (360, 640), interpolation=cv2.INTER_AREA) for f in out]
        cols = min(6, len(tiles)); rows = math.ceil(len(tiles) / cols)
        sheet = np.zeros((rows * 640, cols * 360, 3), np.uint8)
        for i, tl in enumerate(tiles): sheet[(i // cols) * 640:(i // cols + 1) * 640, (i % cols) * 360:(i % cols + 1) * 360] = tl
        Image.fromarray(sheet).save(a.out or os.path.join(R.dir, 'preview.jpg'), quality=88); print('preview', len(tiles)); return
    out = a.out or os.path.join(R.dir, 'out', 'video.mp4'); os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    n0 = int(round(a.start * FPS)); n_total = int(R.total * FPS)
    n1 = min(n_total, int(round(a.end * FPS))) if a.end else n_total
    seg_out = out if not a.splice else os.path.join(R.dir, '_segment.mp4')
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', seg_out], stdin=subprocess.PIPE)
    rd = base_reader(base_path); last = None
    for n in range(n1):
        base = next(rd)
        if base is not None: last = base
        if n < n0: continue
        enc.stdin.write(frame_at(R, n / FPS, base if base is not None else last).tobytes())
        if n % 150 == 0: print(f'{n}/{n1}', flush=True)
    enc.stdin.close(); enc.wait()
    if a.splice:
        fc = (f'[0:v]split[p][q];[p]trim=end_frame={n0},setpts=PTS-STARTPTS[a];[1:v]setpts=PTS-STARTPTS[b];'
              f'[q]trim=start_frame={n1},setpts=PTS-STARTPTS[c];[a][b][c]concat=n=3:v=1:a=0[v]')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.splice, '-i', seg_out, '-filter_complex', fc, '-map', '[v]',
                        '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', out], check=True)
        os.remove(seg_out)
    print('done', out)

if __name__ == '__main__':
    main()
