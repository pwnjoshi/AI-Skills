---
name: reel-split-cam
description: Turn an already-cut talking-head take plus its voice into a 9:16 "split cam" reel - talking head in the top half framed on the face, a second camera / b-roll in the bottom half cut on spoken words with a soft flash and slow push-in, a thin white divider, small dark tags with a yellow dot, word-timed captions in a dark pill sitting on the divider (karaoke fill, chosen key words yellow and larger), optional swaps where one panel grows to full frame and shrinks back, click / whoosh SFX, -14 LUFS mix. Needs the cut take (plus voice) and 1-12 bottom clips. Use when someone wants an explainer with a demo, a reaction or commentary reel, an event recap or any "show while you tell" talking-head reel.
---

# Split cam

Talking head on top, a second camera or b-roll below, captions riding on the white divider between them.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** a speaker explaining something the bottom clips show (a demo, a whiteboard, hands, a product, an event floor).
- **Use for:** commentary over event or trip clips, cut on the words that name them.
- **Not for screen recordings with boxes and zooms:** use reel-screen-callouts.
- **Not for two people talking to each other:** use reel-podcast-clip. Numbered example clips with no voice: reel-examples-breakdown.
- **Not for raw, uncut takes.** Cut fillers and pauses first (for example with reel-paper-lime); this renderer removes nothing.

## Inputs
- **Required:**
  - The cut talking-head video (any aspect, cover-cropped; portrait 9:16 works best) with English speech.
  - 1-12 bottom clips (MP4 / MOV). Portrait phone clips fit the half best; landscape clips lose their sides. Clip sound is never used.
- **Optional:**
  - A separate voice file (otherwise use the video's audio file).
  - Cut words, tags, yellow caption words, swaps, and a music bed the user is allowed to use.
- **Face:** keep the face centre between about 0.25 and 0.6 of the frame height so it sits inside the top window. Only the face height (`cy`) is used; there is no horizontal reframing.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** a missing font falls back to a bold sans with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR` to use it instead.
- **First run:** the first transcription downloads the faster-whisper `small.en` model, about 0.5 GB (`WHISPER_MODEL` env changes it).

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `video`, `voice` and the `bottom` clips. Use absolute paths, or paths relative to the plan file.
3. Run a preview once. This writes the transcript to `WORK/out/words.json`.
4. One bottom clip per idea, cut on the spoken word that names it (`"at": "word"` or `"word#2"`, or `"t"` seconds). Tags only for what is really shown.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/splitcam.py WORK/plan.json --preview     # WORK/out/preview_sheet.jpg (one still per clip and swap, max 8)
```
Open the image and check that:
- The face sits fully inside the top window (not cut at forehead or chin).
- Captions are readable and not over the mouth; tags are not cut off.
- The right clip comes in on the right word.

If something is wrong, fix it (`face.cy`, clip `cy` / `ss`, cut words) and preview again.

## 3. Render and verify
```
python scripts/splitcam.py WORK/plan.json               # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8           # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** must match the voice.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Tags and captions state only what is true** for the footage or what the speaker says. Never invent numbers, prices, results, names, quotes or follower and view counts.
- **Do not name the person on screen** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **`layout`:** `split` 0.5, `divider` (px), `divider_glow`, `divider_alpha`.
- **`top.zoom`; `bottom`:** `zoom`, `push` (0.04 push-in), `cut_flash`, `cut_flash_alpha`.
- **`tags`:** `size`, `pad`, `margin`, `top_y`, `bottom_inset`, `dot`, `pop`, `radius`, `bg_alpha`.
- **`captions`:** `size` 56, `min_size` 40, `max_w`, `max_words` 4, `pad`, `radius`, `bg_alpha`, `key_scale` 1.08.
- **`swap`:** `dur`, `grow`, `shrink`, `cap_y` (caption y while a panel is full frame, 1440).
- **Colours and audio:** `colors` (divider, tag dot, caption key yellow), `sfx` (default `assets/sfx/*.wav`), `sfx_for`, `sfx_db`, `lufs`.

## Limits
- Fixed face framing (no tracking); a speaker who moves a lot leaves the top window.
- Bottom clips are always cover-cropped (no letterbox); landscape clips lose their sides.
- One bottom clip at a time; clip sound is not used. A clip shorter than its slot holds its last frame.
- Caption key words are only the ones you list. English transcription only.
- Tested end to end on Windows with one real 12 s take and 5 phone clips (about 2-3 min CPU render, -14.0 LUFS). macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`"word" is said 0 time(s) in the first N s ... Spoken: ...`:** pick a word from the printed list (spelled as transcribed), or use `"t"` seconds.
- **`bottom clip N: start X s is past the end of ...`:** lower `ss`.
- **`warning: bottom clip N is on screen only 0.3 s`:** two cut words are too close; move one.
- **Face cut off in the top half:** change `face.cy`; 0.35-0.45 suits most phone takes.
- **`split must be between 0.3 and 0.7`:** fix `split`.
- **`font '...': none of [...] found - using ...`:** install Segoe UI Black / Arial Black, or drop a `.ttf` into `assets/fonts/`.

## Done checklist
- [ ] Every caption is what the speaker said, and every tag is true for its clip.
- [ ] The preview sheet was checked: face inside the top window, nothing cut off, clips on the right words.
- [ ] The render is a new file (`_vN`), its length matches the voice, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
