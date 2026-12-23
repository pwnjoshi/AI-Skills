---
name: reel-word-stacks
description: Turn an already-cut 9:16 talking-head video plus its voice into a "bold word stacks" reel - on spoken words, stacks of 1-4 huge caps lines (red / royal blue / white / yellow, extruded, drop shadow) slide in above the head, later lines landing when their own word is spoken; real numbers ("$2,000", "50%") slam in with zoom blur and a flash, lines ending " x" get a red X strike, an optional icon PNG pops beside the head, light punch zoom, small word-timed captions, -14 LUFS mix. Use when someone wants a punchy hook, number / money claim or myth-busting talking-head reel with big stacked words.
---

# Bold word stacks

Talking head with huge mixed-colour caps stacks that land on spoken words, number slams, X strikes and small captions.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** short punchy hooks, reels built around a real number or a "not X, but Y" correction, and walk-and-talk takes.
- **Not for raw, uncut takes.** Cut fillers and pauses first; this renderer does not.
- **Not when the head fills the top of the frame.** Text sits in front of the head; use a split or framed layout instead.
- **Not for Devanagari text.** The stack font is Latin-only.

## Inputs
- **Required:**
  - A cut 9:16 talking-head video (MP4 / MOV) with English speech.
  - Stack lines, each tied to a word the speaker actually says.
- **Optional:**
  - A separate voice file (otherwise use the video's audio file).
  - A transparent icon PNG.
  - A music bed the user is allowed to use.
- **Best footage:** portrait, 10-30 s, with the face centre at about 0.40-0.50 of the height. That leaves room for 3 lines above the head.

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
4. Write the stacks from the speaker's real words. Anchor each stack on the word that starts its idea.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/stacks.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (up to 8 frames)
```
Open the image and check that:
- The stack text is not over the eyes.
- Nothing is cut off at the sides.
- The captions sit above the username area.
- Each stack lands on the right word.

If something is wrong, fix it (face `cy`, fewer or shorter lines, `nth`) and preview again.

## 3. Render and verify
```
python scripts/stacks.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8          # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** must match the voice.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Stack lines say only what the speaker says,** or plain facts the user gave. Never invent numbers, prices, results, names, quotes or follower and view counts.
- **Do not name the person on screen** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **Colours:** `palette` order and `colors` (red, blue, white, yellow, strike, cap_key).
- **`stack`:**
  - `size` 250, `max_w` 1000, `top` 160, `face_gap` 0.24, `min_size` 90.
  - Animation: `enter` / `slide` / `stagger` / `hold` / `exit`.
  - `sync_window` 14 (how many words ahead a later line looks for its own word).
- **`number`:** the slam (`from_scale`, `blur`, `flash_alpha`, `ghosts`). `auto_digits` 3 makes 4-digit years slam.
- **Other effects:** `strike`, `icon` (w 310, dur 1.8, pop, tilt, bob), `punch` (zoom 0.055) and `caption` (y 1500, size 66, max_words 3).
- **Audio:** `sfx` (file paths, default `assets/sfx/*.wav`), `sfx_for`, `sfx_db`, `lufs`.

## Limits
- Text sits in front of the head; there is no person segmentation.
- The face box is fixed; there is no tracking.
- 3-line stacks reach the eyebrows. With a high head the lower lines overlap it, because sizes never go below `min_size`.
- The default stack font is Impact. Symbols it lacks (check marks, emoji, ₹) are dropped with a warning.
- English transcription only.
- Tested end to end on Windows with one real 15 s take. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`"word" is said 0 time(s) ... Spoken: ...`:** use a word from that list, spelled as transcribed (numbers may be joined, for example `2,000`), or set `nth`.
- **`warning: line X never shows`:** the next stack starts first. Space the stacks out or cut lines.
- **`font 'stack': none of [...] found - using ...`:** install Impact (or Anton / Bebas Neue), or drop a `.ttf` into `assets/fonts/`.
- **Text over the eyes:** set `face.cy` to the real face centre, or use 1-2 lines per stack.
- **`KeyError: 'db'`:** the `music` object needs `path`, `start` and `db`.
- **Slow renders:** expect about 2.5-4 min of CPU time for a 15 s reel. The first run also loads Whisper.

## Done checklist
- [ ] Every stack line and caption is something the speaker said, or a fact the user gave.
- [ ] The preview sheet was checked: no text over the eyes or cut off, and each stack lands on its word.
- [ ] The render is a new file (`_vN`), its length matches the voice, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
