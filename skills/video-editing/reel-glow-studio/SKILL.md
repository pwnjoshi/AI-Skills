---
name: reel-glow-studio
description: Turn an already-cut 9:16 talking-head video plus voice into a "dark glow studio" reel - moody teal/orange grade that darkens everything but the face, orange glow arcs circling the head that flare on each beat, text curving over the head, tilted dark panels with big orange gradient words (2.5D perspective), glowing upper-case key-word captions, and an optional circle-mask end card with a gold gradient word and a line; whoosh/shimmer SFX, -14 LUFS. Curves and panels are tied to spoken words. Use when someone wants a bold statement, hook, motivational or "one big idea" talking-head reel with a dark, moody look.
---

# Glow studio

Dark, moody talking head: the face lit and everything else darkened, orange glow arcs around the head, curved text, tilted word panels and a circle end card.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** bold one-idea statements and hooks, motivational or mindset talking heads, and short reels that end on one strong word.
- **Not for raw, uncut takes.** Cut fillers and pauses first (for example with reel-paper-lime); this renderer does not.
- **Not for calm, soft stories:** use reel-editorial-serif.
- **Not for lists or tutorials:** use reel-headline-frame or reel-ui-explainer. For many big word stacks use reel-word-stacks.

## Inputs
- **Required:**
  - A cut talking-head video (MP4 / MOV) with English speech, portrait preferred.
- **Optional:**
  - A separate voice file (otherwise use the video's audio file).
  - Glowing caption words.
  - Curved text over the head (under ~30 characters) and panel words (one short word each), tied to spoken words.
  - An end word and a line under it (the end card fills the last 1.8 s).
  - A music bed the user is allowed to use.
- **Best footage:** a darker room with the speaker near one spot. Bright daylight footage looks less "studio".

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** a missing font falls back to a bold sans with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR` to use it instead.
- **First run:** the first transcription downloads the faster-whisper `small.en` model, about 0.5 GB.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `video` and `voice`. Use absolute paths, or paths relative to the plan file.
3. Run a preview once. This writes the transcript to `WORK/out/words.json`.
4. Write the curve, panels and end word from the speaker's real words, and anchor each event on a word that is actually said.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/looks.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (up to 10 frames)
```
Open the image and check that:
- The light and the darkening are centred on the face, and the arcs circle the head without being cut off.
- The curved text sits above the head and stays inside the frame.
- The panels do not cover the face, and the captions are readable.
- The end-card circle shows the face.

If something is wrong, fix it (face `cx` / `cy` / `h`, shorter text, `nth`) and preview again.

## 3. Render and verify
```
python scripts/looks.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8         # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** must match the voice.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Curves, panels, the end word and captions say only what the speaker says,** or plain facts the user gave. Never invent numbers, prices, results, names, quotes or follower and view counts.
- **Do not name the person on screen** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **`grade`:** `outside` 0.38 (brightness away from the face), `contrast`, `lift`, `teal`, `warm`.
- **`arcs`:** `rx` / `ry` (times face height), `width`, `glow`, `base` (idle strength), `speed`, `sweep`.
- **`caption`:** `y` 1650, `size` 58, `max_words` 4. **`curve`:** `r` (radius, times face height), `size`.
- **`panel`:** `y` 0.66, `w`, `h`, `size` 170, `tilt` 16, `zrot` -5. **`end`:** `secs` 1.8, `d` (circle px), `y`, `size`.
- **Colours:** `orange`, `amber`, `gold_top` / `gold_bot`, `panel`.
- **Audio:** `sfx` (default `assets/sfx/*.wav`), `sfx_for` (panel -> whoosh, curve -> shimmer), `sfx_db` -14, `lufs` -14.
- Another style file can be used with `--style my_style.json`.

## Limits
- Arcs and text are drawn in front of the speaker (no segmentation); panels are a 2.5D tilt, not real 3D.
- The darkening follows a fixed face box; the speaker must stay near it.
- Bright outdoor footage looks less "studio" than a dark room.
- English transcription only.
- Tested end to end on Windows with one real 15 s outdoor take (2.5-7 min render depending on CPU load). macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`"word" is said 0 time(s) in the voice, not 1`:** check `out/words.json`; use `nth` for a later occurrence.
- **The face is dark or the light is beside the head:** `face.cx` / `cy` are wrong; read them off the preview.
- **Curved text runs down the sides:** the text is too long for the radius; shorten it or lower `curve.size`.
- **`end_line` is missing:** it only shows when `end_word` is set.
- **Slow renders:** the full-frame grade and arcs are per-frame work; close other renders.

## Done checklist
- [ ] Curves, panels, the end word and captions are things the speaker said, or facts the user gave.
- [ ] The preview sheet was checked: light on the face, arcs and curve inside the frame, panels off the face.
- [ ] The render is a new file (`_vN`), its length matches the voice, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
