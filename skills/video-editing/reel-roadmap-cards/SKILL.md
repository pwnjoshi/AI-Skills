---
name: reel-roadmap-cards
description: Build a 9:16 "roadmap / step cards" reel from the user's own clips and a song - moody b-roll (desaturated, cool, darkened, vignette + grain, slow push) cut on music beats, a dark header pill on top, one cream "ticket" card per step (big outlined accent numeral on the stub, dashed divider, side notches, bold title + small sub line with "A -> B" arrows, optional thumbnail) flipping in every N beats with a click, progress dots, and an optional CTA pill at the end, -14 LUFS. Needs 2+ background clips, a song and 1-9 steps. Use when someone wants a roadmap, step-by-step plan, "how I would learn X" list or checklist over b-roll.
---

# Roadmap cards

Moody, graded b-roll cut on the beat with one cream ticket card per step flipping in, a header pill and progress dots.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** a short ordered list (1-9 steps) the user really follows or recommends: learning roadmaps, checklists, "3 things I do before X".
- **Use when** the user has calm b-roll but no talking head.
- **Not when the user talks to camera:** use reel-headline-frame or reel-word-stacks.
- **Not for one idea in big typography:** use reel-type-stack. A fact or number explainer: use reel-fast-doc.

## Inputs
- **Required:**
  - At least 2 background video clips (MP4 / MOV). Stills are untested here; use reel-type-stack for photos.
  - A song (mp3 / wav / m4a) the user may use, and a start second.
  - 1-9 steps: a title (aim for under 30 characters) and an optional sub line (under 40).
- **Optional:** header pill text, CTA text, a thumbnail image per step (a PNG logo or cut-out, or a screenshot / photo).
- **Footage:** calm shots without close-up faces; the card covers the centre. Avoid very dark night clips (the grade darkens everything).
- **Length** is set by the music: about (3 + steps x `beats_per_step` + 7) beats. 4 steps at 6 beats on a ~140 BPM song is about 14 s.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages (including `fonttools`, used for glyph fallback), writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** Segoe UI Black / Semibold, Impact and Bahnschrift, with Arial / DejaVu fallbacks. Text with characters the main font lacks (Devanagari, check marks) switches to a `fallback` font from `style.json`. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `footage_dir` (or absolute clip paths), `music`, `header`, `steps` and `cta`.
3. Write steps in the user's own words. `->` in a sub line becomes an accent arrow.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/roadmap.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (up to 8 stills)
```
Open the image and check that:
- The card does not cover a key subject.
- Titles and sub lines do not end in "...".
- The header and CTA are readable, thumbnails fit, and the background is not black.

Fix text length, clip starts or `cx`, or pick brighter clips, then preview again.

## 3. Render and verify
```
python scripts/roadmap.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8           # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** the `dur` printed at the start.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Steps, header and CTA say only what is true for the user** (their own plan or advice). Never invent results, prices, durations ("in 5 weeks"), names, quotes or follower and view counts. Only add a CTA the user will act on.
- **Do not name the people in the b-roll** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. Never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **Card:** `card` (`w` 880, `h` 520, `radius`, `y` 0.47, `notch_r`, `stub_w`, `numeral_size` 330, `title_size` 70 / `title_min` 44, `sub_size` 42, `label` "STEP", `thumb_h` 170).
- **Colours:** `card`, `ink`, `accent` [255,122,48], `pill_bg`, `cta_bg`.
- **Grade:** `sat` 0.3, `gain` 0.62, `tint`, `vignette` 0.55, `grain` 5, `push` 0.07, `blur`.
- **Layout and motion:** `header`, `dots`, `cta` sizes / positions; `anim` timings (`in_s`, `slide_px`, `in_tilt`, `exit_tilt`, `settle_px`, `end_fade_s`).
- **Fonts:** `fonts` + `fallback` (`"Nirmala.ttc#1"` = font file + index inside a collection).
- **Audio:** `sfx` (default `assets/sfx/*.wav`), `sfx_db`, `music_db`, `lufs` -14. Another style file: `--style` or `"style"` in the plan.

## Limits
- Cards are flat 2D (the flip is a squash, not real 3D); one card layout; 1-9 steps.
- The same grade on every clip: very dark night clips go almost black.
- Clips just cycle; there is no per-step clip choice.
- Hindi shows through the fallback font but without complex shaping (some vowel signs and conjuncts are misplaced); fallback text loses letter spacing and heavy weight.
- Long text shrinks, wraps (title and sub up to 3 lines each) and is then cut with "..." plus a warning.
- Tested end to end on Windows with one real clip set (about 65 s CPU for 14 s). macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`plan has no steps` / `plan has no clips`:** fill those lists.
- **`music not found`:** fix `music.path` (absolute, or relative to the plan file).
- **`warning: no room for the image on card N`:** the text is too long for the thumbnail; shorten it or drop the image.
- **`warning: no frames from X at Ns, retrying` / `could not read any frames`:** the start time is past the clip's end, or the file is unreadable; lower `ss` or convert the clip.
- **`font '...': none of [...] found`:** install the font or drop a `.ttf` into `assets/fonts/`.
- **Cards off the beat:** pick a song start or a song with a stronger beat.

## Done checklist
- [ ] Every step, the header and the CTA are true for the user and in their words.
- [ ] The preview sheet was checked: no "...", card not over a key subject, background not black.
- [ ] The render is a new file (`_vN`) and measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
