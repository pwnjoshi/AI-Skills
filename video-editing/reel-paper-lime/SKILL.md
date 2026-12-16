---
name: reel-paper-lime
description: Edit raw talking-head phone takes into a 9:16 Instagram/LinkedIn reel in the "paper-lime" style — tight cough/filler-free cuts, 1.1x speed, A_clean grade, karaoke captions with lime keywords, head shots alternating with off-white paper line-art scenes (giant gradient words, checklist rows, counter badge, application document with SELECTED stamp, face card), pop-in lime/dark cards, LIVE card, blob end card, music + SFX mix at -14 LUFS. Use when the user gives raw selfie/talking-head clips and wants this style of reel, or asks for the "paper lime" / Reel1 style.
---

# paper-lime reel

Reference output: `examples/reel1_plan.json` (the Reel1 grant reel, 47.5 s).
Style constants (colours, caption sizes, grade, cut padding, audio levels) live in `style.json`. Change them there, not in the scripts.

## 0. Setup (once per machine)
`powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`. This installs ffmpeg and the pip packages, then checks the fonts.

## 1. Cut
```
python scripts/cut.py --out WORK [--mirror] takes/1.mp4 takes/2.mp4 ...
```
- Pass the takes in speaking order. Use `--mirror` for front-camera selfie clips where text in the shot reads backwards.
- If the footage is dark or indoor, use `--grade none` or swap the chain in `style.json`. A_clean is for bright outdoor phone footage.
- Outputs: `WORK/base.mov`, `WORK/voice.wav`, `WORK/timeline.json` (take boundaries plus re-transcribed word timings).

## 2. QA the cut. Do not skip this.
```
python scripts/qa.py WORK                      # transcript, loud non-word sounds, repeated words
python scripts/qa.py WORK --spec 0-2 11.8-13.5 # spectrogram PNG of suspicious ranges
```
How to read the spectrogram:
- Harmonic horizontal stripes are speech.
- A vertical broadband smear is a cough or breath.
- A thin full-height line is a cut click.

Also look for stutters and repeats ("so n– next year", "so next year so next year") and for half-started words at take ends.

Remove problems, then re-run qa until it is clean:
```
python scripts/fix.py WORK 0.0-0.33 12.8-13.2
```
Fix.py backs up the previous files as `*_prevN`. Leave about 40 ms of margin around the next word so it doesn't get clipped.

## 3. Write `WORK/plan.json`
Start from `examples/reel1_plan.json`.

**Rules:**
- **Facts only from the speech.** Every number, name and claim on screen must be something the speaker said. Never invent figures, dates or claims.
- **Chunks** are the captions, in spoken order, covering every spoken word.
  - `small` is the lead-in line, which fills in word by word as it is spoken.
  - `big` is the keyword, shown in lime on head shots and in ink on paper scenes. `|` forces a line break.
  - `hide: true` hides the caption when a paper scene already shows those words.
  - `pill: true` puts the big line in a lime pill. Use it for one name per reel.
  - Fix whisper spellings in the chunk text ("alone" for "a loan", "re:Invent." for "re -invent.").
- **Scenes:** exactly one per take, in order. Aim for about 50% head and 50% paper. Never put two paper scenes on the same idea.
  - Cut away from the face where a cut looks bad (a jump or a hand in frame).
- **Anchors** (`at`):
  - `"k:j"` is the start of word j of chunk k, counting small and big words together from 0. `"k:j-0.04"` adds an offset.
  - A number means seconds after the scene start.
  - Pop a card on the word it illustrates.
- Run `python scripts/render.py WORK/plan.json --check`.
  - The difference list must show only spelling or split differences.
  - A `<not heard>` entry means the plan has words the speaker never said. Fix the plan.

**Scene catalogue:**

| kind / type | keys | use for |
|---|---|---|
| `head` | `overlays: [...]` | speaker on camera |
| overlay `card` | `lines:[{text,size,color}]`, `theme` dark\|lime, `check`, `icon`, `x`,`y`,`at` | a price, year, role, "Link in bio" |
| overlay `text` | `text`,`size`,`x`,`y`,`at` | an arrow "→" between two cards |
| overlay `live` | `title`,`sub`,`sticker`,`at` | an event or live session announcement |
| `paper` `facecard` | `crop_y` | a calm intro line ("last year I came here on…") |
| `paper` `giant` | `pre{text,at}`, `word{text,at,size}`, `post{text,at}`, `bg` | one emphasised word ("lakhs", "nobody") |
| `paper` `rows` | `rows:[{icon\|mark:check/x, text, right, strike, at}]` | lists, cost stacks, who-it's-for |
| `paper` `badge_counter` | `prefix`,`value`,`suffix`,`at` | a number that counts up |
| `paper` `document` | `title`,`subtitle`,`type_from`,`type_to`,`highlight{at,line}`,`stamp`,`stamp_at` | an application, form or result |
| any scene | `then:[{at, kind, type, ...}]` | switch to another scene mid-take |

Colour names: `lime`, `ink`, `white`, `muted`, `grey`, `olive`, `light`, `red`.

Top-level keys:
- `end_card: {pre, title, sub}`
- `music: {path, start, db}`
- `sfx: {whoosh, pop, end}`

**Audio sources:** use only music and SFX the user owns or has licensed. If they have none, ask.

## 4. Preview, then render
```
python scripts/render.py WORK/plan.json --preview 1.2,4,8.5,... --out WORK/preview.jpg
python scripts/render.py WORK/plan.json --out WORK/out/v1_video.mp4
python scripts/mix.py WORK/plan.json --video WORK/out/v1_video.mp4 --out WORK/out/v1.mp4
```
- For the preview, pick one time inside every scene and look at the sheet before the full render (about 10 min). Check that:
  - cards don't cover the face;
  - captions sit on the chest area;
  - no text overflows.
- Verify the final file by re-transcribing it or listening at the cut points.

## 5. Fixes: re-render only what changed
```
python scripts/render.py WORK/plan.json --start 23.5 --end 27 --splice WORK/out/v1_video.mp4 --out WORK/out/v2_video.mp4
python scripts/mix.py WORK/plan.json --video WORK/out/v2_video.mp4 --out WORK/out/v2.mp4
```
The splice is frame-exact.

- If the fix changes the cut itself (fix.py), all times after it shift, so do a full render.
- Never overwrite a delivered version. Each round gets v2, v3 and so on.

## 6. Cover and caption (when asked)
- **Cover:** a 1080x1920 frame with the hook in giant gradient type on paper or a blob background, plus a face cut-out or face card. Keep the text inside the centre 1080x1350, because the grid crops to 4:5.
- **Caption:**
  - Open with a hook line that uses the reel's strongest true number.
  - Then 3–5 short lines of value, a CTA that matches the reel's CTA, and 5–10 specific hashtags.
  - No follower counts and no personal backstory the speaker didn't say.

## Known pitfalls
- The ffmpeg in use needs `-/vf file` for long filter scripts; `-filter_script:v` is unsupported.
- When a chunk is removed or added, every later `k:j` anchor shifts. Re-check anchors after editing chunks.
- When cutting at a take end, drop everything after the last word + 0.35 s (the hand reaching for the phone).
- A 1-frame gap or duplicate at a splice means `--start`/`--end` were not on frame boundaries. The script rounds to frames; use multiples of 1/30 s if in doubt.
