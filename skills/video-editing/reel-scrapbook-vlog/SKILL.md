---
name: reel-scrapbook-vlog
description: Build a cozy 9:16 "scrapbook vlog" reel from the user's own clips and stills - clips cut on music beats (or every N seconds) with a warm soft grade (lifted shadows, warm tint, light bloom, grain, slow push), either full frame or as a white-bordered 16:9 photo on a generated paper background; the user's stills become cut-out photo "stickers" (white border, drop shadow, slight tilt, masking tape, bounce pop-in), small handwritten captions per clip, an optional handwritten title and a place/date stamp (red rubber stamp or orange film date). Music + optional clip sound, -14 LUFS. Use when someone wants a trip vlog, day-in-the-life, event recap or photo-dump reel.
---

# Scrapbook vlog

Warm, soft clips in a paper-photo frame with handwritten captions, photo stickers and a place/date stamp.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** trip and event recaps, day-in-the-life, photo dumps where the mood matters more than a message.
- **Use when** the user has stills they want shown next to the clips.
- **Not for a talking-head message:** use reel-split-cam or reel-word-stacks.
- **Not for big text statements over b-roll:** use reel-type-stack. Numbered steps: use reel-roadmap-cards. A fast beat-cut recap with titles: use reel-travel-montage.

## Inputs
- **Required:**
  - Clips in order (MP4 / MOV, up to about 30) with a start second each.
  - A song the user may use (needed for beat cuts), or `"timing": "seconds"`.
- **Optional:** one short caption per clip (under about 40 characters), sticker stills (JPG / PNG; transparent PNGs get an outline border), a title, a stamp place and date (only if known).
- **Framing:** the paper frame crops every clip to 16:9; for portrait phone clips pick the band with `cy` (0 = top). Full frame keeps portrait clips whole, but stickers may cover faces.
- **Length:** 3-60 s. The reel ends at the last cut that fits `seconds`; extra clips are dropped with a note.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** handwriting uses Ink Free / Segoe Print (Windows), then Noteworthy / Bradley Hand (macOS) or Caveat / Indie Flower (install on Linux). Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `footage_dir` (or absolute paths), `clips`, `music` and `stickers`.
3. Write captions, the title and the stamp only from what the user tells you. Ask for the place and date; never guess them.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/scrapbook.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (8 stills)
```
Open the image and check that:
- Stickers do not cover faces, and the stamp is inside the frame.
- Captions are readable, not cut off, and under the right clip.
- The important part of each portrait clip is inside the 16:9 window.

Fix `cy` per clip, sticker `x` / `y`, or caption length, then preview again. Big 12 MP stills make the preview take about a minute.

## 3. Render and verify
```
python scripts/scrapbook.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8             # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** the duration printed at the start.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Captions, title, place and date must be true for the footage.** Never guess a date; leave it blank if unknown. Never invent numbers, names, quotes or follower and view counts.
- **Do not name the people in the footage** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. Never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, stickers, art, brand or copy.

## Style knobs (`style.json`)
- **Grade:** `grade` (`sat`, `contrast`, `gain`, `lift`, `tint`, `glow`, `vignette`, `grain`, `push`).
- **Paper frame:** `paper` (`window_w`, `window_aspect`, `window_y`, `radius`, `border`, shadow, `fibers`, `noise`, `vignette`).
- **Captions:** `caption.paper` / `caption.full` (`font`, `size`, `min`, `color`, `x`, `y_gap` / `y`, `rot`, `w`), plus `fade_s`, `rise_px`, `delay_s`.
- **Title / stickers:** `title` (`size`, `y`, `rot`, colours); `sticker` (`size`, `border`, shadow, `pop_s`, `back`, `spin`, `tape*`, `slots_paper`, `slots_full`).
- **Stamp:** `stamp.rubber` / `stamp.film` (size, position, rotation), `delay_s`.
- **Audio:** `sfx` (pop, click; default `assets/sfx/*.wav`), `sfx_db`, `music_db`, `clip_db`, `lufs`. Another style file: `--style` or `"style"` in the plan.

## Limits
- Hard cuts only (no dissolves); one caption per clip; stickers do not move after landing.
- Sticker slots are fixed positions; in full frame they can cover faces (set `x` / `y` per sticker).
- Tall phone clips are cropped to 16:9 in the paper frame.
- The stamp shows only what is typed; dates are never guessed.
- Emoji and characters the handwriting font lacks are dropped with a warning.
- Tested end to end on Windows with one 12 s paper-frame render (6 real phone clips, 3 stills); full frame was checked in a preview only. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`clip not found` / `music not found`:** fix the path (absolute, or relative to the plan file / `footage_dir`).
- **`note: no music, so cutting every seconds_per_clip`:** beat cuts need a song.
- **`note: only the first N of M clips fit`:** raise `seconds` or lower beats / seconds per clip.
- **`warning: sticker ... is after the end; skipped`:** lower its `t`.
- **`warning: text too long, cut with an ellipsis` / `font has no glyph`:** shorten the caption; emoji are dropped.

## Done checklist
- [ ] Captions, title, place and date are true and come from the user.
- [ ] The preview sheet was checked: no sticker over a face, captions readable and on the right clips.
- [ ] The render is a new file (`_vN`) and measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
