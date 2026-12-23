---
name: reel-meme-letterbox
description: Build a 9:16 "meme letterbox" reel from one of the user's clips - the clip in a letterboxed band (16:9, 4:3, 1:1 or 4:5) on black with bold white Impact-style meme text above (outline, auto-fit, up to 3 balanced lines) and optional text below, or a "comment card" variant (rounded white card, generic grey avatar, typed name and comment) above the clip; an optional second phase at a set second (punch-in, or a hard swap to a second clip with new text and a whoosh / pop), optional timed captions (yellow outlined serif or white bold), and a "full" layout where the clip fills the frame. Keeps the clip's own sound, optional music, -14 LUFS mix. Needs one clip (two for a swap) and the text. Use when someone wants a POV / relatable meme, a reply-to-a-comment reel or a quick trip moment with one line of text.
---

# Meme letterbox

A clip in a black-letterboxed band with bold white meme text (or a comment card) above it.
See `examples/preview.jpg` for the look (rows: meme + swap, comment card + punch-in, full-frame captions) and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** POV / relatable one-liners over a real moment, reply-to-a-comment reels, a quick before / after swap, selfie clips with short timed captions.
- **Not for a voice-over that needs word-timed captions:** use reel-split-cam or reel-word-stacks.
- **Not for many clips cut to music:** use reel-scrapbook-vlog or reel-type-stack.
- **Not for several numbered examples:** use reel-examples-breakdown.

## Inputs
- **Required:** one clip (MP4 / MOV), its start second, and the text (top text, a comment for the comment card, or captions with times).
- **Optional:** a second clip (swap), bottom text, captions, a music bed the user is allowed to use.
- **Length:** 2-60 s. Landscape clips fill a 16:9 band; for portrait clips choose which part shows (`cy`, 0 = top). For selfie clips use the `full` layout.
- **Text length:** top up to 3 lines (about 140 characters), bottom 2 lines (about 70), comment up to 4 lines (about 160), captions 1-2 lines (about 80).

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** the meme font is Impact, then Anton or Arial Black. A missing font falls back to a bold sans with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR` to use it instead.
- **No transcription:** this skill does not use Whisper; captions are timed by hand.

## 1. Write the plan
1. Copy one of `examples/plan_demo.json` (meme + swap), `plan_comment.json` (comment card + punch-in) or `plan_selfie.json` (full frame + captions) to a work folder, for example `WORK/plan.json`.
2. Set `footage_dir` (or absolute `src` paths) and each clip's `ss`. Relative paths resolve from the plan file.
3. Write the user's own text: what really happened, where and when.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/letterbox.py WORK/plan.json --preview    # WORK/out/preview_sheet.jpg (a few seconds)
```
Open the image and check that:
- The text is fully inside the frame, and not over faces in the `full` layout.
- The important part of a tall clip shows in the band.
- The punch point sits on the subject, and phase-2 text is on the right clip.
- Captions are readable.

If something is wrong, fix it (`cy`, `band_y`, text length, punch `fx` / `fy`) and preview again.

## 3. Render and verify
```
python scripts/letterbox.py WORK/plan.json              # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8           # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1 (a warning is printed if the mix is silent).
- **Length:** must match `seconds`.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Meme text must be true for the footage** (where, when, what happened). Never invent numbers, names, quotes, results, follower or view counts, or comments presented as real. The comment name stays the placeholder `sample` unless the user gives a real comment they received and wants it shown.
- **Do not name the person in the footage** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy. The comment card is a generic look, not any app's UI.

## Style knobs (`style.json`)
- **`band`:** `aspect` (1.7778), `y` (0.53), `max_h` (0.56).
- **`top` / `bottom`:** `size`, `min`, `max_lines`, `w`, `leading`, `gap`, `stroke`, `case` (`"upper"` for all caps). **`full_top`:** `y`, `stroke`.
- **`card`:** `w`, `radius`, `avatar`, `name_size`, `text_size`, `text_min`, `text_lines`, `meta`, `heart`, `pop_s`, `delay_s`.
- **`captions`:** per style `font`, `size`, `min`, `color`, `stroke`, `lines`; `y_band`, `y_full`.
- **Other:** `punch` (`zoom`, `in_s`), `text_fade_s`, `sfx` (default `assets/sfx/*.wav`), `sfx_db`, `clip_db`, `music_db`, `lufs`, `fonts`, `colors`.

## Limits
- One clip, or two with a swap; the text changes only at the phase switch.
- The punch-in point and crop are fixed numbers (no tracking); handheld clips can drift out of the punch.
- Captions are timed by hand (no transcription).
- Fonts without a glyph (emoji, CJK) drop those characters with a warning.
- Tested end to end on Windows with real phone clips (10 s meme + swap, 4.5 s comment + punch, 6 s full-frame selfie). macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`phase2.at must be between 0.3 and N s` / `phase2 swap needs a src clip`:** fix `phase2`.
- **`warning: start X s is past the end of ...; using 0` or `... it loops`:** the clip is too short for the length; lower `seconds` or `ss`.
- **`warning: no room for the bottom text under this band`:** lower `band_y` or use a wider band.
- **`warning: the comment card reaches the top of the frame`:** shorten the comment or lower `band_y`.
- **`warning: the meme font has no glyph for ...`:** emoji or CJK removed; rephrase.
- **`warning: text too long ... cut with an ellipsis`:** shorten the text.
- **`clip not found`:** check `footage_dir` and `src`.

## Done checklist
- [ ] The text is true for the footage, and any comment shown is a placeholder or a real one the user chose to show.
- [ ] The preview sheet was checked: text inside the frame, subject in the band, punch on the subject.
- [ ] The render is a new file (`_vN`), its length is right, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The clip sound, music and sound effects are ones the user may publish.
