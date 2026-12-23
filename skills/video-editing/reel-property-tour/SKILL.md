---
name: reel-property-tour
description: Build a calm 9:16 property / venue tour reel from the user's own shots - aerials and room push-ins cut on music beats with no flash, one bold label per shot (orange, white or gold, soft dark band behind it) with a small italic serif line below, clean light grade with light grain, optional soft whoosh on cuts, and a dark end card with a name and tagline, music at -14 LUFS. Needs 3+ shots and a song; labels optional. Labels are fixed on screen (no tracking). Use when someone wants a real-estate listing, apartment / hotel / holiday-rental tour, venue or campus walkthrough, or coworking / studio space showcase.
---

# Property tour (labelled shots)

Slow push-ins on each shot, one big clean label per room or feature with a small italic line, calm beat-timed cuts and a dark end card.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** walkthrough shots of one place (rooms, aerials, amenities) where each shot gets named, and venue / campus / hotel tours where calm pacing matters more than energy.
- **Not for a fast trip or year recap** with flashes and split screens: use reel-travel-montage.
- **Not when someone presents on camera:** use reel-split-cam. A list of steps over b-roll: use reel-roadmap-cards.

## Inputs
- **Required:**
  - 3+ shots in viewing order (phone, gimbal or drone). Steady, slow shots work best; the renderer adds its own slow push.
  - A song (calm, but with a detectable beat) that the user may use, and a start second.
- **Optional:** one label per shot (big word + small italic line), and an end card name and line. Labels must be true for the property.
- **Framing:** shots are cover-cropped to 9:16, so landscape shots lose their sides; keep the subject centred or set `cx`.
- **Length:** each shot uses its clip from `ss`; a shot shorter than its slot freezes on its last frame. Length = total beats x beat length.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** labels use Segoe UI Black (then Impact / Arial Black / DejaVu Sans Bold), the small line Georgia Bold Italic (then DejaVu Serif Italic). Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `footage_dir` (or absolute `src` paths) and `music`.
3. One `clip` scene per shot (`beats` 4 is a calm default, `"flash": false`, `push` 0.08), each with an optional `title`, and an optional `card` scene at the end.
4. Write labels only from facts the user gives (room names, floor, amenities).
5. Set `max_seconds` a little above total beats x beat length, otherwise the end is clipped.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/travel.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (2 stills per scene)
```
Open the image and check that:
- No label covers a face or the key feature.
- The label and the italic line are fully inside the frame and readable on bright shots.
- Each label is on the right shot.

Fix (shorter label, `y`, colour, `scrim`, `cx`, `ss`), then preview again.

## 3. Render and verify
```
python scripts/travel.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 10         # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** the last value of the printed `cuts` list.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Label only what is true:** room names, floor, area and amenities the user confirms. Never invent prices, sizes, availability, numbers, names, quotes or follower and view counts.
- **Do not name the people in the footage** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. Never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **Grade:** `contrast` 1.04, `lift` 0, `warm` 1.02, `sat` 1.06, `vignette` 0.18, `grain` 2 (clean and light).
- **Colours:** `orange` [255,170,60], `white`, `gold`, `ink`, `paper`, `dark` (card background), `shadow`.
- **Fonts:** `bold` (labels), `serif_italic` (small line), `serif`, `heavy`, `sans`.
- **Cuts:** `flash.amount` 0 (no white flash). The renderer also supports `transition` (`tiles` / `strips` / `slice`), but they do not suit this calm look.
- **Audio:** `sfx` (whoosh, pop, click; default `assets/sfx/*.wav`), `sfx_db` -12, `lufs` -14.

## Limits
- Labels are fixed on screen: no motion tracking and no text behind walls or people.
- No presenter captions; combine with another skill for that.
- Beat detection (librosa) can drift on soft songs.
- The big label shrinks to fit; the small italic line does not.
- Tested end to end on Windows with real phone clips of a city (not a property). Real property, drone and gimbal footage are untested. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`RuntimeError: no frames from ...`:** wrong path, or `ss` past the clip's end.
- **`music not found`:** fix `music.path` (absolute, or relative to the plan file).
- **Italic line cut off at the sides:** shorten it.
- **Label hard to read on a bright window or sky:** raise `scrim` (0.45 -> 0.6), switch to `white`, or move `y`.
- **Uneven `cuts` list printed at the start:** move `music.start` to a section with a clear pulse.
- **Slow renders:** about 2-3 min per 15 s; preview first.

## Done checklist
- [ ] Every label and the end card are true for the place.
- [ ] The preview sheet was checked: labels readable, inside the frame, on the right shots, not over faces.
- [ ] The render is a new file (`_vN`) and measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
