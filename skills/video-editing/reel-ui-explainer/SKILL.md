---
name: reel-ui-explainer
description: Turn an already-cut 9:16 talking-head video plus voice into a UI-explainer reel - two-tier captions (small grey context line over big bold yellow key words, soft dark band behind), yellow numbered pill chips popping beside the speaker while the background blurs and dims around the face, and white paper cut-aways with a phone wireframe whose UI blocks build in while the speaker sits in a round corner bubble, pop / whoosh SFX, -14 LUFS. Needs the cut video (+ voice), accent words, and chip / paper lines tied to spoken words; music optional. Use when someone wants a tool list, a "3 apps / features" tip, a product or workflow explainer or a short tutorial told to camera.
---

# UI explainer (yellow chips, paper phone)

Talking head with big yellow two-tier captions, numbered yellow chips and white paper phone cut-aways.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** tips and tool lists ("tool one ... tool two ..."), where each item gets a numbered chip; explaining an app idea or workflow with a generic phone wireframe cut-away.
- **Not when the real app screen must be shown:** use `reel-screen-callouts` or `reel-headline-frame`.
- **Not for story structure with chapters:** use `reel-story-yellow`.
- **Not for Hindi speech:** use `reel-hindi-captions` (transcription here is English only).
- **Not for raw, uncut takes.** Cut fillers and pauses first (for example with `reel-paper-lime`); this renderer does not.

## Inputs
- **Required:** a cut 9:16 talking-head video (MP4 / MOV) with English speech, and chip / paper lines tied to words the speaker says.
- **Voice:** a separate voice file, or the video itself. Its length sets the reel length.
- **Accent words:** words the speaker says that should be big and yellow (strongly recommended; otherwise one is auto-picked per caption).
- **Chips:** short labels (2-3 words; the chip font is 46 px and does not wrap). **Paper cut-aways:** one short title line.
- **Optional:** a music bed the user is allowed to use.
- **Best footage:** portrait, face near the centre (the corner bubble on paper scenes needs room around the face).

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** a missing font falls back to a bold sans with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.
- **First run:** the first transcription downloads the faster-whisper `small.en` model, about 0.5 GB.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `video` and `voice`. Use absolute paths, or paths relative to the plan file.
3. Run a preview once. This writes the transcript to `WORK/out/words.json` and prints each beat's time.
4. Write `beats` in spoken order on real spoken words; set `face` to the real face centre.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/explainer.py WORK/plan.json --preview     # WORK/out/preview_sheet.jpg (a still 0.6 s into each beat, plus start and end)
```
Open the image and check that:
- Chips are not over the eyes, and the face stays sharp inside the blur.
- Captions are readable and not over the mouth.
- The right label sits on the right word, and the corner bubble shows the face.

If something is wrong, fix `x` / `y`, the face box, labels or anchors, and preview again.

## 3. Render and verify
```
python scripts/explainer.py WORK/plan.json               # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8            # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1. **Length:** must match the voice.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Chip labels, paper titles and accent words only name what the speaker says** or what the user confirmed. Never invent tool names, numbers, quotes, results or follower and view counts.
- **Do not name the person on screen** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, icons, music, brand or copy.

## Style knobs (`style.json`)
- **Colours:** `yellow`, `grey`, `ink`, `paper`. **Fonts:** `small`, `big`, `chip`.
- **`captions`:** `y` 1480 px, `small_size` 52, `big_size` 104, `max_words` 4, `stroke`, `paper_y` 1740, `band` 120 (darkness of the band).
- **Other:** `face` (default face box), `blur_sigma` 18, `sfx` (pop, whoosh), `sfx_db` -13, `lufs` -14.

## Limits
- Icons are text glyphs (1-2 characters), not an icon set.
- The phone wireframe is generic; app screenshots are not placed inside it.
- Face focus is a fixed ellipse, no tracking. English transcription only.
- Without accent words the big word is auto-picked (a number first, else the longest non-filler word).
- Tested end to end on Windows with a synthetic presenter and once on a real 15 s take. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`anchor word not found: X`:** the word is not spoken, or beats are not in spoken order (the search only moves forward). Reorder, or add `nth`.
- **`anchor word "X" occurs 1 times, not 2`:** lower `nth`.
- **Crash or stretched corner bubble on a paper beat:** the crop around the face leaves the frame. Keep roughly 1.25*h <= cx <= 1-1.25*h and 0.7*h <= cy <= 1-0.7*h (for h 0.31: cx 0.39-0.61, cy 0.22-0.78), or lower `face.h`.
- **`KeyError: 'dur'`, `'label'`, `'title'` or `'start'`:** the beat or `music` is missing that key.
- **Captions cover the mouth on a low-framed speaker:** raise `captions.y` (smaller number) in `style.json`.
- **`--preview` is slow:** it runs every frame up to the last still and only saves the selected ones.

## Done checklist
- [ ] Every chip, paper title and accent word is something the speaker said, or a fact the user gave.
- [ ] The preview sheet was checked: chips clear of the eyes, face sharp, captions readable, right label on the right word.
- [ ] The render is a new file (`_vN`), its length matches the voice, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
