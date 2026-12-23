---
name: reel-fast-doc
description: Build a 9:16 "fast doc" explainer reel with no talking head - hard cuts on music beats between cards - big bold words on black (or white) with a yellow highlight box wiping over a [bracketed] word, huge number slams (scale-down, shake, white flash) with a label, the user's photos in black & white with grain and an RGB-split glitch entry, an image as a tilted white "article" card with a yellow marker sweep, and a chrome title with a light sweep; flash / glitch cuts, click / whoosh SFX, -14 LUFS. Needs card lines, optional photos / screenshots and a song. Use when someone wants a fast documentary-style explainer, a teaser, a fact rundown or a "story of X" reel built from stills and screenshots.
---

# Fast doc

Hard-cut documentary explainer: one card per group of music beats - highlight-box words, number slams, glitchy black-and-white stills, tilted article cards and a chrome title.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** a fact rundown or teaser built only from text, photos and screenshots; "story of X" explainers; launch teasers with a chrome title.
- **Use when** there is no talking head and no usable video clips.
- **Not for a talking head:** use reel-word-stacks or reel-split-cam.
- **Not for moving b-roll with text:** use reel-type-stack or reel-roadmap-cards. Website demos: reel-device-showcase or reel-screen-callouts.

## Inputs
- **Required:** card lines (text). Each card is one of five kinds: word, number, image, article, title.
- **Optional:** images (JPG / PNG): photos for image cards, page screenshots for article cards. Portrait photos work best (stills are cover-cropped to 9:16); tall screenshots show only their top part.
- **Optional but normal:** a song the user may use, and a start second. Without a song, timing falls back to seconds (1.2 s per card).
- **Length:** cards x beats. Keep reels 8-20 s.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** Segoe UI Black / Semibold and Arial Black by default; missing fonts fall back (Arial Bold, Impact, DejaVu Sans Bold) with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.
- No transcription and no model download. Beat detection uses librosa.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Write the cards only from facts and material the user gave you. Card objects or short card lines both work: `w: words with [highlight]`, `n: 62 | label`, `i: path | caption`, `a: path | caption | 0.3`, `t: TITLE`.
3. Set image paths and `music` (absolute, or relative to the plan file). Give titles and article cards 3-4 beats.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/fastdoc.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (one still per card, up to 8)
```
Open the image and check that:
- The highlight box is on the right word.
- Nothing is cut off and captions are readable.
- Each card has the right image, and the article marker is over the intended line.

If something is wrong, fix lines, `hl_y` or beats and preview again. The run also prints the cut times and total length.

## 3. Render and verify
```
python scripts/fastdoc.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8           # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** matches the printed `dur`.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **On-screen text is only true text** from the user's material. Never invent numbers, prices, names, quotes, dates or follower and view counts; number cards only with real numbers.
- **Do not name people in photos** unless the user did.
- **Article cards:** prefer the user's own pages; no third-party articles they cannot show.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music and SFX:** use only music the user owns or has a licence for. The bundled SFX are synthesised and free to use.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **`fonts`:** bold, number, chrome, label, caption. **`themes.dark` / `light`** colours, **`highlight`** (yellow RGB).
- **`word`:** size 150, min_size 70, max_lines 4, width, stagger, hl_wipe, hl_pad.
- **`number`:** size 430, impact, from_scale, shake_px, flash, label_size / label_min / label_lines.
- **`image`:** push, contrast, grain, glitch_s, glitch_px, vignette.
- **`article`:** card_w 880, aspect 1.22, tilt -2.5, hl_y, hl_h, hl_start, hl_wipe, shadow.
- **Other:** `caption`, `title` (size, sweep_start, sweep_s, stroke), `cut.flash` / `cut.glitch_frames`, `grain`, `sfx` / `sfx_db` per card type, `music_db`, `lufs`.

## Limits
- Stills only: no video inside cards; photo cards are always black and white.
- The article marker is a straight band set by height, not word-aware; tall screenshots show only their top part.
- The theme only changes word and number cards; image, article and title cards stay dark.
- Number cards slam the value (no count-up). Very long word lines get small; long titles lose the chrome look.
- Tested end to end on Windows with one 13 s demo and one other render. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`no beats found after song start N s`:** lower the start, pick another song, or set `"timing": "seconds"`.
- **`file not found: X`:** use absolute paths, or put the file next to the plan.
- **`bad card line: ...`:** card lines must start with `w:`, `n:`, `i:`, `a:` or `t:`.
- **`warning: word card needs N lines` / `number label too long`:** split the card or shorten the label.
- **Cuts feel off-beat:** try a song start on a clear downbeat.
- **Slow:** about 2 min of CPU for 13 s; `--preview` about 25 s.

## Done checklist
- [ ] Every word, number and caption is true and comes from the user's material.
- [ ] The preview sheet was checked: highlight on the right word, nothing cut off, right images.
- [ ] The render is a new file (`_vN`) and measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music, sound effects and images are ones the user may publish.
