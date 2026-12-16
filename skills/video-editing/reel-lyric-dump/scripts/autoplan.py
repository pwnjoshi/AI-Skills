"""Build a first WORK/plan.json from song.json + lyrics.json + clips.json. Edit the plan afterwards.

python autoplan.py WORK [--end-text "Kya?"] [--end-at 10.1] [--exclude 3,7] [--burst-div 4] [--seed 1]

EVERY CUT LANDS ON THE MUSIC GRID. The grid is the song's beats (each nudged onto the nearest real drum onset
within 40 ms) plus even subdivisions between them. Per beat:
  * a lyric phrase is sung over it  -> HOLD: one clip across whole beats (max `max_hold_s`, then change clip on a beat)
  * strong beat, nothing sung       -> BURST: a new clip on every 1/`burst_div` of the beat (4 = 16th notes)
  * any other beat                  -> BEAT: one clip for the beat
  * from `--end-at` (snapped to a beat) -> black end card, text colour flips on every beat
Lyric words pop on their sung onset, nudged onto the 16th-note grid when within 70 ms.
Text layouts rotate per phrase: stagger, center, fontswap. Devanagari lines use center + the Devanagari font.
"""
import argparse, json, os, random
import numpy as np
from common import ST, W, H, FPS, DEVANAGARI

P = ST['pacing']

def phrases_of(words):
    out = []
    for w in words:
        if out and (w['start'] - out[-1][-1]['end'] <= P['phrase_gap_s']) and len(out[-1]) < P['max_words_per_phrase']: out[-1].append(w)
        else: out.append([w])
    return out

def beat_grid(song, dur):
    """beats refined onto real onsets, extended to cover 0..dur with the median beat length"""
    b = np.array(song['beats'], float)
    ons = np.array(song.get('onsets') or song.get('hits') or [], float)
    if len(ons):
        for i in range(len(b)):
            j = np.argmin(np.abs(ons - b[i]))
            if abs(ons[j] - b[i]) <= 0.04: b[i] = ons[j]
    ibi = float(np.median(np.diff(b))) if len(b) > 1 else 0.5
    g = list(b)
    while g and g[0] - ibi > 0.02: g.insert(0, g[0] - ibi)
    while not g or g[-1] + ibi < dur + ibi: g.append((g[-1] if g else 0) + ibi)
    return [round(x, 4) for x in g], ibi

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('work'); ap.add_argument('--end-text'); ap.add_argument('--end-at', type=float)
    ap.add_argument('--exclude', default=''); ap.add_argument('--burst-div', type=int, default=P.get('burst_div', 4)); ap.add_argument('--seed', type=int, default=1)
    a = ap.parse_args(); rnd = random.Random(a.seed); D = a.work
    song = json.load(open(os.path.join(D, 'song.json')))
    lyr = json.load(open(os.path.join(D, 'lyrics.json'), encoding='utf-8')) if os.path.exists(os.path.join(D, 'lyrics.json')) else {'words': []}
    excl = {int(x) for x in a.exclude.split(',') if x.strip()}
    clips = [c for c in json.load(open(os.path.join(D, 'clips.json'), encoding='utf-8')) if c['id'] not in excl and c['bright'] > 22]
    if not clips: raise SystemExit('no usable clips')
    dur = song['dur']; grid, ibi = beat_grid(song, dur)
    strength = dict(zip([round(x, 2) for x in song['beats']], song['strength']))
    def beat_strength(t):
        k = min(strength, key=lambda x: abs(x - t)) if strength else None
        return strength[k] if k is not None and abs(k - t) < ibi / 2 else 0.0
    words = [w for w in lyr['words'] if w.get('text', '').strip()]
    phr = phrases_of(words)
    # end card on a beat
    end_t = dur
    if a.end_text:
        want = a.end_at if a.end_at is not None else dur - P['end_card_s']
        end_t = min([g for g in grid if 0 < g < dur - 0.3], key=lambda g: abs(g - want))
    thr = np.percentile(song['strength'], P['burst_percentile']) if song['strength'] else 1
    spans = [(p[0]['start'] - 0.05, p[-1]['end']) for p in phr]
    def sung(t0, t1):
        return any(min(t1, e) - max(t0, s) > 0.3 * (t1 - t0) for s, e in spans)
    # beat units 0..end_t (the bit before the first grid beat joins the first unit)
    pts = [0.0] + [g for g in grid if 0.03 < g < end_t - 0.03] + [end_t]
    units = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    segs = []; i = 0; max_beats = max(1, int(round(P['max_hold_s'] / ibi)))
    while i < len(units):
        t0, t1 = units[i]
        if sung(t0, t1):
            j = i
            while j + 1 < len(units) and sung(*units[j + 1]) and (j + 1 - i) < max_beats: j += 1
            segs.append(dict(t0=t0, t1=units[j][1], mode='hold')); i = j + 1; continue
        if beat_strength(t0) >= thr and t1 - t0 > 0.15:
            div = max(1, a.burst_div)
            while div > 1 and (t1 - t0) / div < 1.5 / FPS: div //= 2  # never shorter than ~1.5 frames
            for k in range(div):
                segs.append(dict(t0=t0 + (t1 - t0) * k / div, t1=t0 + (t1 - t0) * (k + 1) / div, mode='burst'))
        else:
            segs.append(dict(t0=t0, t1=t1, mode='beat'))
        i += 1
    # clip assignment: holds/beats get the best unused clips, bursts cycle through the rest
    vids = [c for c in clips if c['kind'] == 'video']; pool = list(clips); used = {}
    def pick(need, prefer_video):
        fresh_v = [c for c in vids if not used.get(c['id']) and c['dur'] >= need + 0.2]
        cands = (fresh_v if prefer_video and fresh_v else [c for c in pool if c['kind'] == 'photo' or c['dur'] >= need + 0.2]) or pool
        cands.sort(key=lambda c: (used.get(c['id'], 0), -c['score'])); c = cands[0]; used[c['id']] = used.get(c['id'], 0) + 1
        return c
    ri = rnd.randint(0, len(pool) - 1); last = None
    for s in segs:
        need = s['t1'] - s['t0']
        if s['mode'] == 'burst':
            c = pool[ri % len(pool)]; ri += rnd.randint(1, 3)
            if last is not None and c['id'] == last: c = pool[(ri + 1) % len(pool)]
            src = 0.0 if c['kind'] == 'photo' else round(rnd.uniform(0, max(0.0, c['dur'] - need - 0.1)), 2)
        else:
            c = pick(need, s['mode'] in ('hold', 'beat'))
            src = 0.0 if c['kind'] == 'photo' else round(min(c['best_t'], max(0.0, c['dur'] - need - 0.1)), 2)
        last = c['id']
        s.update(clip=c['id'], path=c['path'], kind=c['kind'], src_t=src, t0=round(s['t0'], 4), t1=round(s['t1'], 4))
    # texts
    sub = sorted({round(g + ibi * q / 4, 4) for g in grid for q in range(4)})
    def snap_text(t):
        n = min(sub, key=lambda x: abs(x - t)); return n if abs(n - t) <= 0.07 else t
    def snap_beat_up(t): return min([g for g in grid if g >= t - 0.02] + [end_t])
    byid = {c['id']: c for c in clips}
    def text_y(t, default):
        s = next((s for s in segs if s['t0'] - 1e-3 <= t < s['t1']), None)
        fs = byid.get(s['clip'], {}).get('faces') if s else []
        if fs is None: return int(H * 0.64) if default == H // 2 else default
        if not fs: return default
        top = min(f[1] for f in fs) * H; bot = max(f[1] + f[3] for f in fs) * H
        if bot + 120 < ST['safe_area']['bottom'] - 80: return int(min(max(bot + 200, default), ST['safe_area']['bottom'] - 120))
        return int(max(top - 160, ST['safe_area']['top'] + 80))
    texts = []; layouts = ['stagger', 'center', 'fontswap']
    for k, p in enumerate(phr):
        if p[0]['start'] >= end_t: continue
        pe = min(snap_beat_up(p[-1]['end']), end_t)
        lay = 'center' if any(DEVANAGARI.search(w['text']) for w in p) else layouts[k % len(layouts)]
        y0 = None
        for i, w in enumerate(p):
            t0 = snap_text(w['start']); nxt = snap_text(p[i + 1]['start']) if i + 1 < len(p) else pe
            if t0 >= end_t: break
            if lay == 'stagger':
                big = i % 2 == 0; x = W / 2 + (-170 if i % 4 == 0 else 150 if i % 4 == 2 else rnd.choice([-60, 60]))
                if y0 is None: y0 = text_y(t0, 560)
                texts.append(dict(text=w['text'], t0=t0, t1=pe, style='serif_red' if big else 'serif_white', x=round(x),
                                  y=round(min(y0 + i * 170, ST['safe_area']['bottom'] - 60)), fx=None))
            elif lay == 'center':
                st = 'deva_white' if DEVANAGARI.search(w['text']) else 'serif_white'
                texts.append(dict(text=w['text'], t0=t0, t1=min(nxt, end_t), style=st, x=W // 2, y=text_y(t0, H // 2), fx=None))
            else:
                texts.append(dict(text=w['text'], t0=t0, t1=min(nxt, end_t), style='bold_red', x=W // 2, y=text_y(t0, H // 2), fx='fontswap'))
    plan = dict(song='song.wav', dur=dur, tempo=song.get('tempo'), grid=grid, segments=segs, texts=texts,
                end_card=dict(t0=end_t, text=a.end_text, style='end_bold', colors=['red', 'cream']) if a.end_text else None,
                grade=ST['grade'])
    json.dump(plan, open(os.path.join(D, 'plan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    from collections import Counter
    cm = Counter(s['mode'] for s in segs)
    cuts = [s['t0'] for s in segs[1:]] + ([end_t] if a.end_text else [])
    dv = max(a.burst_div, 1); fine = sorted({round(g0 + (g1 - g0) * q / dv, 4) for g0, g1 in zip(grid, grid[1:]) for q in range(dv)} | set(grid))
    off = [min(abs(np.array(fine) - c)) for c in cuts] if cuts else [0]
    print(f"plan: {len(segs)} shots ({cm['hold']} hold, {cm['burst']} burst, {cm['beat']} beat), {len(texts)} text cues, "
          f"{len(set(s['clip'] for s in segs))} clips, end card {'at %.2fs' % end_t if a.end_text else 'none'} | "
          f"tempo {song.get('tempo')} BPM, beat {ibi * 1000:.0f} ms | cuts on grid: {sum(o < 0.002 for o in off)}/{len(off)}")

if __name__ == '__main__':
    main()
