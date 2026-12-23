---
name: reel-editorial-serif
description: Turn an already-cut 9:16 talking-head video plus voice into a soft "editorial serif" reel - full-frame take with a gentle warm faded grade, captions that mix small white sans words with big italic serif key words on one baseline over a soft dark band, an optional two-line header (italic line + BOLD line, black or white picked from the background), black dot-pill labels just above the head, big bold punch words, and tilted white-bordered photo cards sliding in; pop/whoosh SFX, -14 LUFS. Labels, punches and cards are tied to spoken words. Use when someone wants a calm personal story, founder note, lifestyle or reflective talking-head reel with the face kept full frame.
---

# Editorial serif

Full-frame talking head with a soft warm grade; captions mix small sans words and big italic serif key words, with pill labels, punch words and photo cards on spoken words.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** personal stories, founder notes, "what I learned" reflections, calm lifestyle talking heads, and showing a few of the user's own photos while they talk about them.
- **Not for raw, uncut takes.** Cut fillers and pauses first (for example with reel-paper-lime); this renderer does not.
- **Not for lists with a fixed title and checklist:** use reel-headline-frame.
- **Not for dark, high-energy hooks:** use reel-glow-studio or reel-word-stacks. For several cover-style cards use reel-song-cards.

## Inputs
- **Required:**
  - A cut talking-head video (MP4 / MOV) with English speech, portrait preferred (cover-cropped to 1080x1920).
- **Optional:**
  - A separate voice file (otherwise use the video's audio file).
  - A two-line header: an italic line and a bold line (true and short; it shrinks to fit).
  - Big serif caption words and their colour (cream, gold, rose, sky or forest).
  - Pill labels and punch words tied to spoken words (one punch word, about 8 letters max, reads best).
  - Photo cards: the user's own photos or screenshots, one spoken word per card.
  - A music bed the user is allowed to use.
- **Best footage:** headroom above the head for labels and cards, and the face near one spot.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** the serif is Bodoni italic, then Georgia italic, then DejaVu Serif italic. A missing font falls back with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR` to use it instead.
- **First run:** the first transcription downloads the faster-whisper `small.en` model, about 0.5 GB.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `video`, `voice` and each card's `src`. Use absolute paths, or paths relative to the plan file.
3. Run a preview once. This writes the transcript to `WORK/out/words.json`.
4. Write the header, labels and punch words from the speaker's real words, and anchor each event on a word that is actually said.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/looks.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (up to 10 frames)
```
Open the image and check that:
- The header is readable and not on the face.
- The labels sit above the head, not on the eyes, and the cards do not cover the face.
- The serif caption words fit on 1-2 lines.
- The punch words land on the right moment.

If something is wrong, fix it (face `cy` / `h`, wording, `accent_color`, `nth`) and preview again.

## 3. Render and verify
```
python scripts/looks.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8         # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** must match the voice.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Header, labels, punches and captions say only what the speaker says,** or plain facts the user gave. Never invent numbers, prices, results, names, quotes or follower and view counts.
- **Do not name the person on screen** unless the user did.
- **Photo cards must be the user's own** photos or screenshots.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **`grade`:** `contrast` 0.93, `lift` 10, `sat` 0.88, `warm` 1.045.
- **`caption`:** `y` 1430, `small` 54, `big` 132, `max_words` 5, `width` 940, `band` 0.32 (darkening behind captions).
- **`header`** (`y`, `italic`, `bold` sizes), **`label`** (`y`, `size`), **`punch`** (`y` 0.14 of the height, `size` 230).
- **`card`:** `top`, `min_h`, `max_h`, `max_w`, `border`, `rot`. **`dur`:** default length per event type.
- **Colours:** `cream`, `gold`, `rose`, `forest`, `sky`; `accent_default` is cream.
- **Audio:** `sfx` (default `assets/sfx/*.wav`), `sfx_for` (label -> pop; card, punch -> whoosh), `sfx_db` -15, `lufs` -14.
- Another style file can be used with `--style my_style.json`.

## Limits
- Text sits in front of the speaker; text behind the head would need person segmentation, which is not included.
- The face box is fixed; there is no tracking.
- Forest green reads best on bright footage; cream is the safe default.
- English transcription only.
- Tested end to end on Windows with one real 15 s take (about 3 min render). macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`"word" is said 0 time(s) in the voice, not 1`:** the word is not in the transcript as written. Check `out/words.json`; use `nth` for a later occurrence.
- **Labels land on the forehead or cards cover the head:** the face box is wrong; set `face.cy` / `face.h` from the preview.
- **Serif key words wrap to 3 lines:** use shorter phrases (`caption.max_words`) or fewer `accent` words.
- **`font 'serif': none of [...] found - using ...`:** install Bodoni or Georgia, or drop an italic serif `.ttf` into `assets/fonts/`.
- **Slow renders:** expect about 3 min of CPU time for a 15 s reel; more with other renders running.

## Done checklist
- [ ] The header, labels, punch words and captions are things the speaker said, or facts the user gave.
- [ ] The preview sheet was checked: header off the face, labels above the head, cards clear of the face.
- [ ] The render is a new file (`_vN`), its length matches the voice, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The photos, music and sound effects are ones the user may publish.
