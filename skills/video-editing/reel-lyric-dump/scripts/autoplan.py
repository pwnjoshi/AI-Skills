"""Build a first WORK/plan.json from song.json + lyrics.json + clips.json. Edit the plan afterwards.

python autoplan.py WORK [--end-text "Kya?"] [--exclude 3,7] [--seed 1]

Pacing (from the reference reel):
  * while a lyric phrase is sung -> HOLD one clip for the whole phrase (slow push-in), words appear as sung
  * strong beats with no lyric  -> BURST: a new clip every `burst_frames` frames
  * other beats                 -> one clip per beat
  * last `end_card_s` seconds   -> black end card, text colour flips on every beat
Text layouts rotate per phrase: stagger (red serif big / white serif small, scattered), center (one word at a time),
fontswap (bold red word that flickers between bold sans and serif italic). Devanagari words use the Devanagari font.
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

def snap_up(t, beats, limit):
    nxt = [b for b in beats if b >= t - 0.02]
    return min(nxt[0] if nxt else limit, limit)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('work'); ap.add_argument('--end-text', default=None)
    ap.add_argument('--exclude', default=''); ap.add_argument('--seed', type=int, default=1)
    a = ap.parse_args(); rnd = random.Random(a.seed); D = a.work
    song = json.load(open(os.path.join(D, 'song.json')))
    lyr = json.load(open(os.path.join(D, 'lyrics.json'), encoding='utf-8')) if os.path.exists(os.path.join(D, 'lyrics.json')) else {'words': []}
    excl = {int(x) for x in a.exclude.split(',') if x.strip()}
    clips = [c for c in json.load(open(os.path.join(D, 'clips.json'), encoding='utf-8')) if c['id'] not in excl and c['bright'] > 22]
    if not clips: raise SystemExit('no usable clips')
    dur = song['dur']; beats = [b for b in song['beats'] if b < dur - 0.05]; strength = song['strength']
    words = [w for w in lyr['words'] if w.get('text', '').strip()]
    phr = phrases_of(words)
    end_t = round(dur - P['end_card_s'], 3) if a.end_text else dur
    if a.end_text and beats:
        cand = [b for b in beats if b <= end_t + 0.25 and b >= end_t - 0.5]; end_t = cand[-1] if cand else end_t
    thr = np.percentile(strength, P['burst_percentile']) if strength else 1
    # hold windows from phrases
    holds = []
    for p in phr:
        s = max(0.0, p[0]['start'] - 0.04); e = snap_up(p[-1]['end'], beats, end_t)
        if e - s < 0.3: e = min(end_t, s + 0.5)
        if s < end_t: holds.append([s, min(e, end_t)])
    merged = []
    for h in holds:
        if merged and h[0] <= merged[-1][1] + 0.05: merged[-1][1] = max(merged[-1][1], h[1])
        else: merged.append(h)
    # timeline
    edges = sorted(set([0.0] + beats + [end_t]))
    edges = [e for e in edges if e <= end_t]
    segs = []; t = 0.0
    def in_hold(x): return next((h for h in merged if h[0] - 1e-3 <= x < h[1] - 1e-3), None)
    while t < end_t - 1e-3:
        h = in_hold(t)
        if h:
            e = h[1]
            if e - t > P['max_hold_s']:  # long phrase: change clip on a beat inside it
                inner = [b for b in beats if t + 0.5 <= b <= min(e - 0.4, t + P['max_hold_s'])]
                e = inner[-1] if inner else min(e, t + P['max_hold_s'])
            segs.append(dict(t0=t, t1=e, mode='hold')); t = e; continue
        nh = min([h[0] for h in merged if h[0] > t + 1e-3] + [end_t])
        nb = min([e for e in edges if e > t + 1e-3] + [end_t]); t1 = min(nb, nh)
        bi = max([i for i, b in enumerate(beats) if b <= t + 1e-3] + [0])
        if strength and strength[bi] >= thr and t1 - t > 0.12:
            step = P['burst_frames'] / FPS; x = t
            while x < t1 - 1e-3: segs.append(dict(t0=x, t1=min(t1, x + step), mode='burst')); x += step
        else:
            segs.append(dict(t0=t, t1=t1, mode='beat'))
        t = t1
    # drop slivers shorter than one frame
    clean = []
    for s in segs:
        if clean and s['t1'] - s['t0'] < 1 / FPS: clean[-1]['t1'] = s['t1']
        elif not clean and s['t1'] - s['t0'] < 1 / FPS: s['t1'] = s['t1']; clean.append(s)
        else: clean.append(s)
    if len(clean) > 1 and clean[0]['t1'] - clean[0]['t0'] < 1 / FPS: clean[1]['t0'] = 0.0; clean.pop(0)
    segs = clean
    # clip assignment
    vids = [c for c in clips if c['kind'] == 'video']; pool = list(clips); used = {}
    def pick(need, prefer_video):
        fresh_v = [c for c in vids if not used.get(c['id']) and c['dur'] >= need + 0.2]
        cands = (fresh_v if prefer_video and fresh_v else [c for c in pool if c['kind'] == 'photo' or c['dur'] >= need + 0.2]) or pool
        cands.sort(key=lambda c: (used.get(c['id'], 0), -c['score'])); c = cands[0]; used[c['id']] = used.get(c['id'], 0) + 1
        return c
    ri = 0
    for s in segs:
        need = s['t1'] - s['t0']
        if s['mode'] == 'burst':
            c = pool[ri % len(pool)]; ri += rnd.randint(1, 3)
            src = 0.0 if c['kind'] == 'photo' else round(rnd.uniform(0, max(0.0, c['dur'] - need - 0.1)), 2)
        else:
            c = pick(need, s['mode'] == 'hold')
            src = 0.0 if c['kind'] == 'photo' else round(min(c['best_t'], max(0.0, c['dur'] - need - 0.1)), 2)
        s.update(clip=c['id'], path=c['path'], kind=c['kind'], src_t=src, t0=round(s['t0'], 3), t1=round(s['t1'], 3))
    # texts: keep off faces in the clip that is on screen
    byid = {c['id']: c for c in clips}
    def text_y(t, default):
        s = next((s for s in segs if s['t0'] - 1e-3 <= t < s['t1']), None)
        fs = byid.get(s['clip'], {}).get('faces') if s else []
        if fs is None: return int(H * 0.64) if default == H // 2 else default  # faces unknown: stay below the usual face area
        if not fs: return default
        top = min(f[1] for f in fs) * H; bot = max(f[1] + f[3] for f in fs) * H
        if bot + 120 < ST['safe_area']['bottom'] - 80: return int(min(max(bot + 200, default), ST['safe_area']['bottom'] - 120))
        return int(max(top - 160, ST['safe_area']['top'] + 80))
    texts = []; layouts = ['stagger', 'center', 'fontswap']
    for k, p in enumerate(phr):
        pe = min(snap_up(p[-1]['end'], beats, end_t) + 0.05, end_t)
        if p[0]['start'] >= end_t: continue
        lay = 'center' if any(DEVANAGARI.search(w['text']) for w in p) else layouts[k % len(layouts)]
        for i, w in enumerate(p):
            nxt = p[i + 1]['start'] if i + 1 < len(p) else pe
            if lay == 'stagger':
                big = i % 2 == 0; x = W / 2 + (-170 if i % 4 == 0 else 150 if i % 4 == 2 else rnd.choice([-60, 60]))
                y0 = text_y(w['start'], 560) if i == 0 else y0
                texts.append(dict(text=w['text'], t0=w['start'], t1=pe, style='serif_red' if big else 'serif_white', x=round(x), y=round(min(y0 + i * 170, ST['safe_area']['bottom'] - 60)), fx=None))
            elif lay == 'center':
                st = 'deva_white' if DEVANAGARI.search(w['text']) else 'serif_white'
                texts.append(dict(text=w['text'], t0=w['start'], t1=nxt, style=st, x=W // 2, y=text_y(w['start'], H // 2), fx=None))
            else:
                texts.append(dict(text=w['text'], t0=w['start'], t1=nxt, style='bold_red', x=W // 2, y=text_y(w['start'], H // 2), fx='fontswap'))
    plan = dict(song='song.wav', dur=dur, segments=segs, texts=texts,
                end_card=dict(t0=end_t, text=a.end_text, style='end_bold', colors=['red', 'cream']) if a.end_text else None,
                grade=ST['grade'])
    json.dump(plan, open(os.path.join(D, 'plan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    from collections import Counter
    cm = Counter(s['mode'] for s in segs)
    print(f"plan: {len(segs)} cuts ({cm['hold']} hold, {cm['burst']} burst, {cm['beat']} beat), {len(texts)} text cues, "
          f"{len(set(s['clip'] for s in segs))} clips used, end card {'at %.2fs' % end_t if a.end_text else 'none'}")

if __name__ == '__main__':
    main()
