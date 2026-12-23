---
name: reel-story-yellow
description: Turn an already-cut 9:16 talking-head video plus voice into a storytelling-explainer reel - word-by-word captions stacked beside the speaker (bold white, with chosen keywords in a yellow handwritten glow), yellow comic speech bubbles that pop and wobble, chapter pills ("Next," + "The Conflict") sliding in, white speed-line streaks, zoom-blur transitions with a whoosh, text on a curve under the face, a tilted comic panel on yellow halftone, warm and dim-spotlight grades, -14 LUFS. Needs the cut video (+ voice), keywords and chapter / bubble / curved-text lines tied to spoken words. Use when someone wants a story-structured lesson, a "3 parts of X" explainer, a personal story or a teaching reel.
---

# Storytelling explainer (story-yellow)

Talking head with stacked side captions, yellow handwritten keywords, comic bubbles and chapter pills, in a warm comic-explainer look.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** a talking head that tells a story or explains in parts (first / next / lastly), with 3-7 keywords to stand out and 1-3 short reactions that fit a bubble.
- **Not for raw, uncut takes.** Cut fillers and pauses first; this renderer does not cut (output length = voice length).
- **Not for tool lists with UI cut-aways:** use reel-ui-explainer or reel-screen-callouts.
- **Not for loud one-claim hooks:** use reel-kinetic-redwhite or reel-word-stacks. Hindi speech: reel-hindi-captions. No talking head: reel-fast-doc.

## Inputs
- **Required:**
  - A cut 9:16 talking-head video (MP4 / MOV) with English speech.
  - At least one chapter, bubble or curved-text line, each tied to a word the speaker says.
  - Keywords the speaker says (3-7 works best).
- **Optional:** a separate voice file (otherwise the video's audio is used), a music bed the user is allowed to use.
- **Best footage:** portrait, face roughly centred, with room on the left (captions sit at x 0.07, y 0.6) and above the head (bubbles at y ~0.18). The face box is manual; there is no tracking.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** Segoe UI Black (bold), Ink Free (handwritten) and Bahnschrift (comic) by default; missing fonts fall back (Caveat, Permanent Marker, Arial Bold, DejaVu Sans) with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`. A handwritten font matters most for the look.
- **First run:** the first transcription downloads the faster-whisper `small.en` model, about 0.5 GB.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `video` and `audio` (absolute, or relative to the plan file). Set `face` from a real frame.
3. Run a preview once. This writes the transcript to `WORK/out/words.json`.
4. Put beats on real spoken words ("first", "next", "lastly"), bubbles on reactions the speaker says, and pick keywords from the transcript.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/story.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (one still per beat)
```
Open the image and check that:
- Bubbles do not cover the eyes or mouth, and side captions are not over the face.
- Chapter pills are readable.
- Curved text sits under the chin and is not off-frame.
- The right element appears on the right beat.

If something is wrong, fix `x` / `y`, the face box, anchors or text length and preview again.

## 3. Render and verify
```
python scripts/story.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8         # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** must match the voice.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Bubbles, chapters, curved text and keywords say only what the speaker says,** or facts the user confirmed. Never invent numbers, names, quotes, results or follower and view counts.
- **Do not name the person on screen** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music and SFX:** use only music the user owns or has a licence for; leave `music` out otherwise. The bundled SFX are synthesised and free to use.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **Colours:** `colors.yellow` / `black` / `white` / `pill`. **Fonts:** `bold`, `hand`, `comic`.
- **`side_words`:** `enabled`, `x` 0.07, `y` 0.6, `max_words` 4, `size` 64, `key_size` 104, `glow_px`.
- **`bubble`:** `size`, `pad`, `outline`, `pop_s`. **`chapter`:** `kicker_size`, `label_size`, `y` 0.3.
- **Effects:** `speed_lines` (count, len, width, speed, alpha), `zoom_blur` (dur, strength, steps), `curve_text` (size, radius, start_deg, span_deg, char_s), `panel` (bg, dot_px, scale, rot, border).
- **`grade`:** contrast, warmth, dim, grain. **`face`**, **`audio`:** `lufs` -14, `music_db`, `whoosh` / `pop` files and dB.

## Limits
- Not implemented: illustrated B-roll, newspaper or corkboard scenes, scribbles, multi-shot comic strips.
- The face box is manual; there is no tracking. Curved text is per-letter on an arc, without kerning.
- English transcription only; no visual timeline.
- Tested end to end on Windows with one real 15 s take and a synthetic 15 s demo. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`word 'X' not in transcript: ...`:** the beat or element word is not spoken, or is spelled differently (numbers). Element `at` words must come at or after their beat word.
- **`KeyError: 'x'` on a bubble:** bubbles need `x` and `y`.
- **Stale timings after replacing the voice:** run with `--retranscribe` or use a new work folder.
- **Curved text cut off or over the mouth:** correct `face.cy` / `h` first, then `radius`, `start_deg`, `span_deg`, or shorten the text.
- **`font 'hand': none of [...] found`:** install a handwritten font (for example Caveat) or drop a `.ttf` into `assets/fonts/`.
- **`audio not found, skipped: .../assets/sfx/...`:** run `python scripts/gen_sfx.py`.

## Done checklist
- [ ] Every keyword, bubble, chapter and curved line is something the speaker said, or a fact the user gave.
- [ ] The preview sheet was checked: nothing over the eyes, nothing cut off, each element on its beat.
- [ ] The render is a new file (`_vN`), its length matches the voice, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
