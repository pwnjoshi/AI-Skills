---
name: reel-compare-panels
description: Build a 9:16 "compare panels / before-after" reel from two of the user's own clips. "side" mode - two rounded video panels (thin border, soft shadow) playing in sync on a procedural paper background (white / beige / dark) under a two-line header (bold sans + italic serif), a small grey label over A and a bold accent label over B, staggered slide-in, optional accent pulse on B and a CTA pill. "reveal" mode - clip A full frame with a small label, then a wipe or white flash to clip B and an optional italic serif end title. Needs two clips; song optional. Use when someone wants a before/after edit, a two-version comparison, a raw-vs-edited clip or an A->B reveal.
---

# Compare panels

Two of the user's clips side by side on paper, or one clip wiping or flashing into the other.
See `examples/preview.jpg` for the look (top row side mode, bottom row reveal mode) and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** a real before/after (raw vs graded edit, old vs new setup, two takes, two places), or a single A -> B reveal with one switch.
- **Not for more than two clips or a list of examples:** use `reel-examples-breakdown`.
- **Not for showing the editing process itself:** use `reel-timeline-overlay` or `reel-screen-callouts`.

## Inputs
- **Required:** clip A and clip B (MOV / MP4), each with a start second.
- **Optional:** labels (24 characters or less), a header `[bold line, italic line]` (side), a CTA (28 characters or less, side), the switch time, transition and end title (reveal), a song the user is allowed to use.
- **Footage:** side panels are 492x940 centre cover-crops, so portrait clips fit best; wide landscape shots lose their sides (set `cx` / `cy`). Pick starts where both clips have motion; a clip that ends early freezes on its last frame.
- **Length:** 3-30 s; default 10 s.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** a missing font falls back to a bold sans with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.
- **Non-Latin text (optional):** `pip install fonttools` lets text the style fonts cannot draw (Devanagari, CJK ...) switch to a font from `fonts.fallback`.

## 1. Write the plan
1. Copy `examples/plan_demo.json` (side) or `examples/plan_demo_reveal.json` (reveal) to a work folder, for example `WORK/plan.json`.
2. Set `a.src` and `b.src` and their starts. Use absolute paths, or paths relative to the plan file.
3. Confirm what A and B really are (which one is earlier or edited) before writing labels.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/compare.py WORK/plan.json --preview       # WORK/out/preview_sheet.jpg (about 6 stills)
```
Open the image and check that:
- Subjects are not cut off by the panel crop.
- Labels, header and end title do not end in "...", and each label matches its panel.
- The end title is readable over the dimmed frame.

If something is wrong, fix `ss`, `cx` / `cy`, the text or the switch time, and preview again.

## 3. Render and verify
```
python scripts/compare.py WORK/plan.json                 # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8            # frame sheet + length + loudness
```
- **Loudness:** -14 LUFS ±1 when there is a song or clip sound. **Length:** must match `seconds`.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Labels, header and CTA must be true for the two clips.** Write "Before / After" only if B really is the edited or later version. Never invent results, numbers, names, quotes or follower and view counts.
- **Do not name people in the clips** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **`tones`** (bg, ink, muted, border, shadow, noise, vignette) and **`accents`** (orange, blue, green, red, gold).
- **`side`:** `panel_w` 492, `panel_h` 940, `gap`, `panel_y`, `radius`, `header1_size` 112 / `header2_size` 98, `header_min` 0.6, `label_a_size` / `label_b_size`, `cta_y`, `cta_size`, `slide_s`, `stagger`, `pulse_s`, `pulse_scale`.
- **`reveal`:** `label_y`, `label_size`, `wipe_s`, `wipe_slope`, `flash_s`, `push`, `end_s`, `end_size`, `end_dim`.
- **Other:** `fonts` + `fonts.fallback`, `grade`, `fade_frames`, `sfx`, `sfx_at`, `sfx_db`, `lufs`.

## Limits
- Panels are centre cover-crops (492x940); `cx` / `cy` are set by hand.
- Two clips per video; no drag-slider wipe between panels. One switch in reveal mode, fixed wipe direction.
- The paper texture is procedural, not scanned paper.
- Long headers and titles wrap to two lines, then get "..."; text without spaces (Chinese, Japanese) cannot wrap. Fallback fonts are upright sans; emoji show as boxes.
- Without a song or clip sound the audio is SFX only (about -24 LUFS) or silent, not -14.
- The preview skips beat detection (it uses a cache after a first render), so pulse and switch stills can be up to 0.4 s off.
- Tested end to end on Windows with two short demos (side and reveal) on phone clips. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`clip not found: ...`:** wrong path; relative paths start from the plan's folder.
- **`tone must be one of ...` / `accent must be one of ...` / `transition must be wipe or flash`:** fix the spelling.
- **`note: start Ns is past the end of X -> holding its last frame`:** lower `ss`.
- **`note: no song and no clip audio -> SFX only ...`:** add a song, or clips with sound, if -14 LUFS is needed.
- **`beat detection skipped: ...`:** librosa failed; the switch and pulse stay at the given times.
- **Boxes instead of letters:** install `fonttools`, and make sure a font for that script is in `fonts.fallback`; or use Latin text.

## Done checklist
- [ ] Labels, header, CTA and end title are true for the two clips.
- [ ] The preview sheet was checked: subjects in frame, no "..." in the text, labels on the right panels.
- [ ] The render is a new file (`_vN`), its length is right, and it measures -14 LUFS ±1 (when there is a bed).
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
