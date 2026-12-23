---
name: reel-screen-callouts
description: Build a 9:16 screen-recording tutorial reel - a screen recording or a tall screenshot that scrolls sits in a rounded window on a blurred dark fill of itself; on chosen seconds or spoken words the camera punches in on a region and a red rounded callout box is drawn on (scale-in, slight wobble, outside dimmed) with a short red label pill; numbered step chips on top, word-timed captions with key words on red pills, an optional round face bubble from a talking-head take that moves out of the way, click / pop / whoosh SFX, -14 LUFS. Needs a screen recording or screenshot, box positions, and usually a voice-over. Use when someone wants an app / website / tool tutorial, a "how to" walkthrough or a settings explainer.
---

# Screen tutorial callouts

A screen in a rounded window with red callout boxes, punch zooms, step chips, captions and an optional face bubble.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** "how to" walkthroughs of an app, site or tool; pointing at specific buttons or settings; tutorials with a voice-over.
- **Not for a polished showcase of a whole site:** use `reel-device-showcase`.
- **Not when the talking head is the main shot:** use `reel-split-cam` or `reel-ui-explainer`.
- **Not for stills-only explainers without UI:** use `reel-fast-doc`.

## Inputs
- **Required:** a screen recording (MP4 / MOV) or a screenshot (PNG / JPG; tall full-page shots scroll).
- **Required:** 1 or more callouts, each with a time (seconds or a spoken word) and a box `x, y, w, h` in source pixels (measure in any image viewer; for a video, grab a frame) or 0-1 fractions.
- **Optional:** a voice-over (WAV / MP3), a talking-head video in sync with the voice for the face bubble (its audio is used as the voice if no voice is given), step texts, a source tag, a music bed the user is allowed to use.
- **Length:** the voice length, or the recording length. A screenshot without a voice needs `seconds`.
- **Recordings:** portrait or tall recordings fill best; 16:9 recordings sit letterboxed in the middle (use zoom callouts). Record a still moment for each callout, because boxes do not follow moving UI.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** a missing font falls back to a bold sans with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.
- **First run:** the first transcription downloads the faster-whisper `small.en` model, about 0.5 GB.
- **Demo page:** `python scripts/make_page.py` draws a placeholder page to `assets/demo/page.png` (used by the example plan).

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `screen.src`, `voice` and `face.src`. Use absolute paths, or paths relative to the plan file.
3. Run a preview once. This writes the transcript to `WORK/out/words.json`.
4. Measure each box and time each callout to the word that names that UI element.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/callouts.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (one still per callout)
```
Open the image and check that:
- Each box sits on the right element, and its label is not cut off.
- The face bubble does not cover a callout.
- Captions are readable and the step text is complete.

If something is wrong, fix the boxes, times or zoom, and preview again.

## 3. Render and verify
```
python scripts/callouts.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8            # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1. **Length:** must match the voice (or `seconds`).
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Label the source honestly with the tag:** a screenshot is not a screen recording, and a sample or placeholder page must say so.
- **Labels and steps describe only what is really in that region.** Never invent numbers, results, UI, names or follower and view counts.
- **Do not name the person in the face bubble** unless the user did.
- **Only record screens the user may show,** with no private data, keys or tokens visible.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **`screen`:** `x` 40, `y` 290, `w` 1000, `max_h` 1090, `radius`, `fill_dim`, `fill_blur`.
- **`camera`:** `move` 0.5, `chain_gap` 0.7, `zoom_fill` 0.78, `max_zoom` 2.6, `default_zoom`.
- **`callout`:** `dur` 1.9, `stroke` 9, `radius`, `draw`, `wobble_px`, `spot_dim` 0.38, `lead` 0.12, `label_size` 42.
- **Other:** `step` (`y` 196, `max_w` 640), `tag`, `bubble` (`d` 270, `side`, `zoom` 1.9, `pulse`), `captions` (`y` 1545, `size` 58, `max_words` 4), `colors`, `sfx_for`, `sfx_db`, `lufs`.

## Limits
- No simulated cursor, clicks or typing: a screenshot is only panned and zoomed.
- Callout boxes are fixed to source pixels; they do not follow UI that moves in a recording.
- Wide 16:9 recordings sit letterboxed in the middle of the frame. Box positions are typed by hand.
- Fixed face box for the bubble (no tracking). English transcription only.
- Tested end to end on Windows with a drawn sample page and a real talking-head voice, not a real screen recording. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`callout N: box [...] is outside the WxH source`:** boxes are in source pixels; check the real resolution (phone recordings may be rotated).
- **`"word" is said 0 time(s) in the first N s`:** pick a word from the printed list, or use seconds.
- **`... is timed on the word "x" but there is no voice track`:** add `voice`, or use `t`.
- **`a screenshot with no voice needs "seconds"` / `nothing to hear: give a voice, a song or callouts`:** add the missing input.
- **`warning: callout N is on screen only 0.3 s`:** space the callouts further apart.
- **Slow renders:** about 3-4 min of CPU time for 12 s.

## Done checklist
- [ ] The tag says honestly what the screen is; labels and steps match what is on screen.
- [ ] The preview sheet was checked: boxes on the right elements, labels complete, bubble clear of callouts.
- [ ] The render is a new file (`_vN`), its length is right, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
