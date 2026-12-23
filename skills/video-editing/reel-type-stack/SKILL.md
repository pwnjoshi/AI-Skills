---
name: reel-type-stack
description: Build a 9:16 "type stack" reel from the user's own clips and a song - footage cycled on music beats, dimmed, desaturated, slow push and grain, while 1-4-word text lines arrive on beats and stack into a centred block - big serif (#), small italic serif (_), letter-spaced sans caps, *gold* accent words, --- to wipe the stack, an odometer year whose last digits roll (2026 -> 2027), a repeat wall of one phrase with older copies dimming, and a final line shown alone; soft click / whoosh SFX, -14 LUFS. Needs clips (or stills), a song and short lines. Use when someone wants a manifesto, teaser, year-end or brand-line reel built on typography over moody footage.
---

# Type stack

Serif and sans lines landing on the beat and stacking over dimmed, cycled footage.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** a short statement or manifesto in 5-15 short lines, teasers, year-end "see you in 2027" reels, a brand line ending on a name.
- **Use when** the user has b-roll or photos but no voice-over.
- **Not for an ordered list of steps:** use reel-roadmap-cards. Facts, numbers and screenshots: use reel-fast-doc.
- **Not for a talking head:** use reel-word-stacks or reel-editorial-serif. Quiet sentence cards between footage: use reel-manifesto.

## Inputs
- **Required:**
  - 1+ clips (MP4 / MOV) or stills (PNG / JPG / WEBP). A still gets the slow push only.
  - A song with a clear beat that the user may use, and the second to start it at.
  - The lines: 1-4 words each, about 32 visible characters at most.
- **Optional:** a rolling year (`@2026>2027`), an end line, SFX on or off.
- **Footage:** anything works. It is dimmed by about 58% and cover-cropped to 9:16 (`cx` per clip). Text sits over the centre, so faces get covered; prefer hands, places and motion.
- **Length** follows the lines: 2 lead beats + lines x `beats_per_line` + 5 end beats. Aim for 8-15 s.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** the look uses Bodoni (falls back to Georgia, then DejaVu Serif) and Franklin Gothic (then Arial / DejaVu Sans). A missing font falls back with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `clips` and `music`. Use absolute paths, or paths relative to the plan file.
3. Write the lines in the user's own words, using the markup below.

| Markup | Result |
|---|---|
| `#a stack` | big serif |
| `_this is` | small italic serif |
| `of words` | medium letter-spaced sans caps |
| `*word*` | gold accent (inside any line) |
| `---` | wipe the stack and start a new one |
| `@2026>2027` | odometer year; the changing digits roll one slot later |
| `%5 #again` | repeat wall: 5 copies, one per `repeat_beats`, older ones dim |

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/type_stack.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (up to 8 stills, incl. the year roll)
```
Open the image and check that:
- No line is cut off or wrapped awkwardly.
- The gold words are the right ones and the year roll lands.
- Text is readable over the brightest clip.

If something is wrong, split long lines, change clip order or starts, or change `beats_per_line`, then preview again.

## 3. Render and verify
```
python scripts/type_stack.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8              # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** about the beat count you planned (printed as `duration` at the start).
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Lines say only what is true or neutral for the user.** Never invent numbers, results, names, quotes or follower and view counts. A year roll implies a statement ("see you in 2027"): use it only when true.
- **Do not name the people in the footage** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. Never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **Fonts:** `fonts` (big / small / year serif, sans) and `fallback_fonts` (cjk, hangul, indic, other).
- **Type:** `sizes` (big 172, small 80, sans 58, year 340), `tracking`, `gap`, `colors.gold`, `block_cy` 0.47, `max_width` 0.86.
- **Footage:** `grade` (`dim` 0.42, `sat` 0.7, `vignette`, `grain`, `push`).
- **Motion:** `anim` (`in_s`, `rise`, `blur`, `out_s`, `roll_s`, `repeat_dim`, `end_dark`).
- **Timing defaults:** `timing` (a plan's `timing` overrides them). **Fitting:** `fit` (`wrap_below` 0.55, `wrap_scale` 0.75, `wrap_rows` 3).
- **Audio:** `sfx` (default `assets/sfx/*.wav`), `sfx_db`, `lufs`. Another style file: `--style my_style.json` or `"style"` in the plan.

## Limits
- Text sits over the footage; there is no masking behind people.
- One font per line kind; gold is the only accent colour.
- The odometer needs the same digit count on both sides and only rolls up.
- Lines over 1-4 words wrap into 2-3 smaller rows; a single very long word only shrinks.
- Made for Latin script: other scripts fall back to a plain font, and Indic text is not shaped correctly.
- Beat detection (librosa) can drift on songs without a clear beat.
- Tested end to end on Windows with one set of real phone clips and one song (about 1 min CPU for 14 s). macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`music not found` / `KeyError: 'start'`:** the plan needs `"music": {"path": ..., "start": 0}` with a real file.
- **`clip not found` / `cannot read image`:** fix the path, or convert the file to MP4 / PNG / JPG.
- **`year from/to need the same number of digits`:** write `@2026>2027`, not `@99>100`.
- **`font '...': none of [...] found`:** install the font or drop a `.ttf` into `assets/fonts/`.
- **Lines off the beat:** try another song start with a clearer beat.

## Done checklist
- [ ] Every line is true or neutral and in the user's words.
- [ ] The preview sheet was checked: nothing cut off, gold words right, readable on every clip.
- [ ] The render is a new file (`_vN`) and measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
