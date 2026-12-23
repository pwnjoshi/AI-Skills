---
name: reel-headline-frame
description: Turn an already-cut 9:16 talking-head video plus voice into a "headline frame" explainer - black frame, a fixed bold title on top (*word* in yellow, optional small grey kicker above), the speaker in a rounded video window, numbered yellow checklist pills that stack up inside the window on spoken words and stay, 1-3 word captions under the window with one yellow key word, and optional screenshot / screen-recording cut-aways inside the window with the speaker in a round bubble; pop/whoosh SFX, -14 LUFS. Use when someone wants a how-to, tips, checklist, tech explainer or "3 things you need" talking-head reel with a fixed title.
---

# Headline frame

Black 9:16 frame: a fixed title on top, the speaker in a rounded window, numbered yellow pills stacking inside the window as each item is said, word captions below.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** how-to and tips reels where one title says what the video is about; lists and checklists (each item becomes a numbered pill on its spoken word); tech explainers that briefly show a screenshot or screen recording.
- **Not for raw, uncut takes.** Cut fillers and pauses first (for example with reel-paper-lime); this renderer does not.
- **Not for full-screen screen tutorials with callout boxes:** use reel-screen-callouts.
- **Not for moody or emotional talking heads:** use reel-editorial-serif or reel-glow-studio. For big kinetic word hooks use reel-word-stacks.

## Inputs
- **Required:**
  - A cut talking-head video (MP4 / MOV) with English speech. Portrait is best; it is cover-cropped to 1080x1920 and the window shows a square crop around the face.
  - A short, true title (2 lines max; it shrinks down to 48 px to fit).
- **Optional:**
  - A separate voice file (otherwise use the video's audio file).
  - Checklist pills tied to spoken words (2-4 pills, labels under ~30 characters read best).
  - One screenshot (PNG / JPG / WEBP; tall pages scroll) or one screen recording for cut-aways.
  - A kicker line, yellow caption words, and a music bed the user is allowed to use.
- **Best footage:** the face stays roughly in one place (there is no tracking).

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** a missing font falls back to a bold sans with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR` to use it instead.
- **First run:** the first transcription downloads the faster-whisper `small.en` model, about 0.5 GB.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `video`, `voice` and (if used) `screen`. Use absolute paths, or paths relative to the plan file.
3. Run a preview once. This writes the transcript to `WORK/out/words.json`.
4. Write the title and pills from the speaker's real words. Anchor each pill and cut-away on the word that starts its idea.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/looks.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (up to 10 frames)
```
Open the image and check that:
- The title is fully visible and does not touch the window.
- The pills do not cover the eyes and their labels are not cut off.
- The captions are readable and each pill lands on the right word.
- The cut-away shows the right part of the screen.

If something is wrong, fix it (face `cx` / `cy`, shorter labels, `nth`) and preview again.

## 3. Render and verify
```
python scripts/looks.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8         # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** must match the voice.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Title, pills and captions say only what the speaker says,** or plain facts the user gave. Never invent numbers, prices, results, names, quotes or follower and view counts.
- **Do not name the person on screen** unless the user did.
- **Screenshots and recordings must be the user's own** (or ones they may publish).
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **`window`:** `x` 40, `y` 560, `w` 1000, `h` 1000, `r` 44 (corner radius), `zoom` 1.0 (> 1 crops tighter).
- **`title`:** `y` 360, `size` 84, `max_lines` 2. **`caption`:** `y` 1715, `size` 72, `max_words` 3.
- **`pill`:** `h` 84, `gap` 14, `size` 42, `inset` 34. **`dur`:** default `screen` cut-away length 3.0 s.
- **Colours:** `bg`, `yellow`, `grey` (kicker), `line` (window frame), `ink`.
- **Audio:** `sfx` (default `assets/sfx/*.wav`), `sfx_for` (pill -> pop, screen -> whoosh), `sfx_db` -14, `lufs` -14.
- Another style file can be used with `--style my_style.json`.

## Limits
- The window crop uses a fixed face box; there is no tracking.
- One screenshot or recording per video; a recording continues where the last cut-away stopped.
- The title stays the same for the whole video.
- Pills stack upward from the window bottom; more than about 5 climb into the face.
- English transcription only.
- Tested end to end on Windows with one real 15 s take (about 1.5 min render on an idle CPU). macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`"word" is said 0 time(s) in the voice, not 1`:** the word is not in the transcript as written. Check `out/words.json`; numbers may be written as digits or split (`$2` + `,000`). Use `nth` for a later occurrence.
- **A whoosh plays but the cut-away shows nothing:** `screen` is missing from the plan.
- **`cannot read image ...`:** the screenshot path is wrong; use an absolute path or one relative to the plan.
- **The window shows a forehead or chin:** set `face.cy` (0 = top) and `face.cx` from the preview.
- **A long pill label gets small:** labels shrink to fit (min 26 px); shorten the label.
- **`font '...': none of [...] found - using ...`:** install Segoe UI (or Arial / DejaVu Sans), or drop a `.ttf` into `assets/fonts/`.

## Done checklist
- [ ] The title, every pill and every caption is something the speaker said, or a fact the user gave.
- [ ] The preview sheet was checked: title clear of the window, pills off the eyes, each pill on its word.
- [ ] The render is a new file (`_vN`), its length matches the voice, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music, screenshots and sound effects are ones the user may publish.
