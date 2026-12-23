---
name: reel-travel-montage
description: Build a 9:16 beat-synced travel / year-recap montage from the user's own clips - a big word or year ("2026") used as a mask filled with footage that opens to full frame, gold serif title cards with an optional small kicker, a triple stacked split screen sliding in, cuts snapped to detected music beats with a white flash or break-apart transitions (tiles / strips / slice), warm grade + vignette + grain (or a teal night preset), darkened end title, music + SFX at -14 LUFS. Needs 3+ clips and a song with a clear beat. Use when someone wants a trip recap, year-in-review reel, event highlight montage or city / festival edit.
---

# Travel / year-recap montage

Fast beat-cut montage: a year or word filled with footage that bursts open, gold serif titles, a three-strip split screen and a darkened end title.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** many short travel or event clips plus a song, as a music-only recap (no talking).
- **Not for a calm labelled walkthrough of one place:** use reel-property-tour. A cozy photo-frame recap: use reel-scrapbook-vlog.
- **Not when the user talks on camera:** use reel-split-cam. Text lines stacking over clips: use reel-type-stack.

## Inputs
- **Required:**
  - 3+ video clips (phone clips are fine; rotation is applied by FFmpeg). Each scene uses its clip from a start second `ss`.
  - A song with a clear drum beat that the user may use, and the second to start it at. Soft or beatless songs make cuts drift.
- **Optional:** the masked word or year, a place title, an end title. All must be true for the footage.
- **Framing:** clips are cover-cropped to 9:16, so landscape clips lose their sides; `cx` chooses which part stays.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** titles use Georgia Bold (then Cambria / DejaVu Serif Bold), the mask word Impact (then Anton / Bebas Neue). Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.

## 1. Write the plan
1. Copy one of the examples to a work folder, for example `WORK/plan.json`:
   - `examples/plan_demo.json` - white flash cuts (the default look).
   - `examples/plan_tiles.json` - break-apart transitions (tiles / strips / slice).
   - `examples/plan_night.json` - the darker teal night preset (`"style": "style_night.json"`).
2. Set `footage_dir` (or absolute `src` paths) and `music`. Use absolute paths, or paths relative to the plan file.
3. Order the scenes. A typical shape: `mask_title` (8 beats) -> `clip` with a title (6) -> `split3` (6) -> short `clip`s (3 each) -> `end_title` (5).
4. Set `max_seconds` a little above the total; it clips the end.

Scene types: `mask_title`, `clip`, `split3`, `end_title`, `card`. All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/travel.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (2 stills per scene + mid-transition stills)
```
Open the image and check that:
- Titles are not over faces, and the mask word is fully inside the frame.
- Each scene shows the right clip, with no black frames.
- The printed `cuts [...]` list has even gaps.

Fix `ss`, `cx`, `size`, `y` or `beats`, then preview again.

## 3. Render and verify
```
python scripts/travel.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 10         # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** the last value of the printed `cuts` list.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Titles state only true things:** the real place, the real year, the real event. Never invent numbers, names, quotes or follower and view counts.
- **Do not name the people in the footage** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. Never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`, `style_night.json`)
- **Grade:** `contrast` 1.08, `lift` -4, `warm` 1.05, `sat` 1.12, `vignette` 0.35, `grain` 4, optional `tint` [r, g, b] (the night style uses a teal tint and a pale-teal `gold`).
- **Colours / fonts:** `colors` (gold, white, paper, dark, shadow), `fonts` (serif, serif_italic, heavy, sans; first found wins).
- **Split / flash:** `split` (`gap` 10, `slide_s` 0.35, `stagger` 0.12), `flash` (`amount` 0.35, `s` 0.12).
- **Transitions:** `transitions` (duration `s` 0.3, tiles grid / stagger / distance, strips `n`, slice `angle`, `sfx_db` -13).
- **Audio:** `sfx` (default `assets/sfx/*.wav`), `sfx_db` -12, `lufs` -14.
- **Choosing a style file:** `"style"` in the plan, or `--style style_night.json` on the command line (wins over the plan).

## Limits
- No visual timeline: edit the scene list, preview, re-render (about 2.5 min per 14 s on a laptop CPU).
- Beat detection (librosa) can drift on soft songs.
- No speed ramps, map or route animation, or stabilisation.
- Break-apart transitions freeze the outgoing shot's last frame during the 0.3 s break.
- Tested end to end on Windows with real phone clips: a 14 s flash demo, a 14 s tiles demo and a 9 s night-preset demo. Not tested on drone or 4K HDR footage. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`RuntimeError: no frames from ...`:** wrong `src` / `footage_dir`, or `ss` is past the clip's end. If a clip runs out mid-scene its last frame is held (looks frozen): lower `ss`.
- **`music not found`:** fix `music.path` (absolute, or relative to the plan file).
- **`KeyError` on a colour or SFX name:** it is not in the chosen style. `orange`, `ink` and the `bold` font exist only in the property-tour style.
- **Cuts off the beat or an uneven `cuts` list:** choose a song section with clear drums or move `music.start`; `lead_beats` shifts all cuts.
- **Video shorter than expected:** `max_seconds` clips the end.

## Done checklist
- [ ] Every title is true for the footage.
- [ ] The preview sheet was checked: no title over a face, mask word inside the frame, right clip per scene.
- [ ] The render is a new file (`_vN`) and measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
