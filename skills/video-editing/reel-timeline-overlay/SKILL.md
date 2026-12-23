---
name: reel-timeline-overlay
description: Build a 9:16 "editing timeline overlay" reel from the user's own clips - footage in the lower ~60% (cover-cropped, gentle push) and a drawn dark non-linear-editor panel in the top ~40% (teal, graphite or green) with ruler, timecode, a red playhead synced to real time, track headers V1 / A1 / A2..., the clips and song as blocks, and one coloured block per sound effect that pops onto its track exactly when that SFX is mixed in, its waveform drawn from the real file. Music + SFX at -14 LUFS. Needs 1-8 clips, SFX layer times (or "auto") and an optional song. Use when someone wants a behind-the-edit, "how I sound-design" or SFX-stacking reel over a calm shot.
---

# Timeline overlay

A drawn editor timeline on top, the footage below, and SFX blocks popping in exactly when you hear them.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** showing how sound design stacks up on a shot; "behind the edit" teasers; SFX-heavy b-roll moments over a static or calm shot.
- **Not for a real recording of an editor:** use `reel-screen-callouts`.
- **Not for raw vs edited:** use `reel-compare-panels` (reveal mode).
- **Not for a talking head with captions:** use `reel-split-cam` or `reel-word-stacks`.

## Inputs
- **Required:** 1-8 clips (MOV / MP4) in order, each with a start second.
- **SFX layers:** a time, a label and a sound-effect name per layer, or `"auto"`. Names are matched loosely against the files in `assets/sfx/` (or `sfx_dir`): pop, click, whoosh, flash, magic, suspense after setup, plus any of your own.
- **Optional:** a song the user is allowed to use (`auto` times then snap to its beats; without it they use a 1 s grid), the panel colour, a panel title (30 characters or less).
- **Footage:** the lower 1080x1144 area is a centre cover-crop. Portrait clips fit best; landscape loses its sides (set `cx`). Clip audio is not used.
- **Length:** 4-60 s; clips without a set duration split the length evenly.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Your own sounds:** drop them into `assets/sfx/` (or point `sfx_dir` at a folder). Each block's waveform is drawn from the real file.
- **Fonts:** a missing font falls back to a bold sans with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set the clips and the song. Use absolute paths, or paths relative to the plan file.
3. Cluster 3-4 layers within about 1.5 s for the stacked look (the demo uses 1.0 / 1.4 / 1.8 / 2.2 s and 6.9 / 7.3 / 7.8 / 8.3 s).
4. Give clips and the song a `label` if their file names should not show on the panel.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/timeline.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (up to 8 stills)
```
Open the image and check that:
- Blocks land on the right rows and their labels are readable.
- The panel title is not clipped.
- The subject is visible in the lower area.

If something is wrong, fix the times, labels, `cx` or theme, and preview again.

## 3. Render and verify
```
python scripts/timeline.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8            # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1. **Length:** must match `seconds`.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Keep the overlay truthful:** every SFX block is exactly the sound mixed at that time. Never draw blocks for sounds that are not there; use a labelled marker (a layer without `sfx`) instead.
- **Labels are generic or true** (SFX name, clip name, "Step one"). Never invent claims, numbers, names, quotes or follower and view counts.
- **Do not name people in the footage** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music and SFX:** use only sounds the user owns or has a licence for. If they have no song, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, UI art, brand or copy.

## Style knobs (`style.json`)
- **`layout`:** `panel_y`, `panel_h` 676, `footage_y` 776, `px_per_s` 160 (about 5.6 s visible), `playhead_at` 0.34, `track_h_max`, `max_tracks` 6.
- **`themes`:** teal / graphite / green colours, including the `sfx` block palette. **`text`:** sizes and the default `sequence` title.
- **`motion`:** `pop_s`, `pop_from`, `flash_s`, `push`, `fade_out_s`. Also `grade` and `chrome` (dots, badges, ticks, `min_block_w`, `marker_s`).
- **Audio:** `music_db` -13, `sfx_db` -3 (peak-normalised), `peak_to_rms_db` 9, `lufs` -14; `auto_short_s`, `auto_first_s`, `auto_gap_s`, `grid_start_s`; `display_names` (label shown for a file name when a layer has no label).

## Limits
- No clip audio is mixed, only the song and the SFX.
- Blocks keep the full SFX file length, including leading silence.
- Up to 4 SFX rows; if all 4 are still playing, a new block overlaps the tail of the one ending soonest.
- V1 / A1 are single blocks per clip / song; cuts inside a clip are not shown.
- The UI fonts have no CJK glyphs; emoji are not coloured. A clip shorter than its share holds its last frame.
- Tested end to end on Windows with two phone clips and a song. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`no sound effect matching "X" in ... Available: ...`:** use one of the listed names, or add the file to `assets/sfx/`.
- **`need at least one clip` / `cannot read a frame from ...` / `no frames from ...`:** a bad path, or a start past the end; lower `ss`.
- **`beat detection failed: ...`:** `auto` layers fall back to a 1 s grid.
- **Peaks near 0 dBFS with dense clusters:** lower `peak_to_rms_db` or spread the layers.

## Done checklist
- [ ] Every block matches a sound that really plays at that moment; labels are true.
- [ ] The preview sheet was checked: blocks on the right rows, readable labels, subject visible.
- [ ] The render is a new file (`_vN`), its length is right, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
