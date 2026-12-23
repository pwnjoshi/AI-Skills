---
name: reel-portfolio-type
description: Build a 9:16 portfolio / personal-brand typography reel with no footage - big number count-up with a green fill rising inside the digits, typed intro lines with a green accent dot, "I build" + big swapping words with dashboard cards (or the user's screenshots) fanning in, a dark-mode switch with a circular wipe to black, letter-scramble tool names, a dot grid getting denser while a number counts, and a halftone portrait end card with name / handle, click and whoosh SFX, optional music, -14 LUFS (geometric sans type, light grey to black). Needs a portrait image and true numbers / words. Use when someone wants a "what I build" intro, a freelancer or developer portfolio reel, a personal-brand intro or a year-in-numbers post.
---

# Portfolio typography

Clean geometric type on light grey that flips to black: count-up number, typed hello, swapping "I build" words, scrambled tool names, dot grid, halftone portrait.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** a personal intro or portfolio reel where the user has real numbers (projects, clients, years) and a portrait; "what I do / what I use" reels with no footage at all.
- **Not for showing an actual website or app:** use reel-device-showcase (site mockups) or reel-screen-callouts (recording).
- **Not for a fast fact rundown with photos:** use reel-fast-doc.
- **Not for talking on camera:** use a talking-head skill such as reel-headline-frame.

## Inputs
- **Required:**
  - A portrait image (PNG / JPG). Best: a cut-out or a face on a plain background, face in the upper half (the name sits at 78% height).
  - The opening number and its label - real.
- **Optional:** up to 3 intro lines, swapping words, tool names, a dot-grid number and label, end title and subtitle, screenshots of the user's own work for the swap cards, a music bed the user may use.
- **Keep text short:** nothing wraps. Intro lines about 12 characters, swap words about 10, tool names about 10.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** Century Gothic by default; missing fonts fall back (Bahnschrift, Futura, Montserrat, Arial, DejaVu Sans) with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`. A geometric sans matters most for the look.
- No transcription and no model download: this skill has no voice.

## 1. Write the plan
1. Ask for the real numbers, words, tools and the portrait; confirm what each number counts.
2. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
3. Replace every value. Set `image` (and optional `images`, `music`) as absolute paths or relative to the plan file.
4. Drop scenes the user has no true content for (for example `dots` without a second real number).

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/portfolio.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (one still per scene)
```
Open the image and check that:
- No word runs off the right edge.
- The number label is readable.
- The halftone face is recognisable and not under the title.
- Dark mode starts where expected.

If something is wrong, shorten words, lower `size`, adjust `cy` / `cell` and preview again.

## 3. Render and verify
```
python scripts/portfolio.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8             # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** the sum of the scene durations.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Every number must be real** and confirmed by the user; nothing checks them. Never invent counts, clients, results, names, quotes or follower and view counts.
- **Tool names only if the user really uses them.** Screenshots in `images` must be the user's own work.
- **Do not name the person in the portrait** unless the user gave the name for the end card.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music and SFX:** use only music the user owns or has a licence for. The bundled SFX are synthesised and free to use.
- **References are for analysis only.** Never copy another creator's text, screenshots, portrait, music or brand.

## Style knobs (`style.json`)
- **`colors`:** `light` [234, 234, 232] background, `dark` [8, 8, 9], `ink`, `light_text`, `green` [118, 204, 36] accent, `mute` (subtitle).
- **`fonts`:** `num` (bold), `title` and `ui` (regular); first font found wins.
- **Audio:** `sfx` (click, whoosh), `sfx_db` -14, `lufs` -14.
- Scene sizes and durations are set per scene in the plan.

## Limits
- Numbers must be real; nothing checks them for you.
- Cards are drawn dashboard mock-ups unless `images` are given.
- No 3D objects or true letter morphs (scramble instead). The halftone is a plain dot screen; best with a cut-out portrait on a plain background.
- Text never wraps or auto-shrinks. Counts are whole numbers (4.5 shows as 5).
- Tested end to end on Windows with a 14.2 s no-footage demo (14.2 s, -13.9 LUFS) and a drawn placeholder portrait. A real portrait and real screenshots are untested. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **Word or line cut off on the right:** shorten it or lower that scene's `size` (hello and swap start at x = 130 px; tech is centred).
- **Decimal number shows rounded:** use a whole number plus `suffix`, or a different stat.
- **`KeyError: 'to'` / `'words'` / `'lines'` / `'image'`:** a required scene key is missing.
- **Error in halftone:** the portrait path is wrong (relative paths start at the plan folder).
- **Clicks sound loud without music:** only the SFX are normalised to -14 LUFS; add a music bed or accept it.
- **`font 'num': none of [...] found`:** install Century Gothic or Montserrat, or drop a `.ttf` into `assets/fonts/`.

## Done checklist
- [ ] Every number, word and tool name is true and confirmed by the user.
- [ ] The preview sheet was checked: nothing cut off, face readable, dark mode in the right place.
- [ ] The render is a new file (`_vN`) and measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music, sound effects, portrait and screenshots are ones the user may publish.
