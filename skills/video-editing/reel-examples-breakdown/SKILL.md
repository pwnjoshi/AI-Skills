---
name: reel-examples-breakdown
description: Build a 9:16 "examples breakdown" reel from the user's own clips - black frame, big bold title on top with one *yellow* word, example clips shown one at a time in a rounded window (entry zoom, soft flash, slow push), a yellow numbered pill with a short label per example, an optional small stat pill (only text the user types), progress dots, an optional talking-head intro (full frame with captions) that shrinks into the window, cuts snapped to the music beat, music ducked under the intro voice; whoosh/click SFX, -14 LUFS. Use when someone wants a "3 examples of ...", hook breakdown, portfolio, trip highlights or numbered clip list reel.
---

# Examples breakdown

Black 9:16 frame with a fixed title; the user's clips play one at a time in a rounded window, each with a numbered yellow pill, cut on the beat.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** "3 examples of ..." and hook breakdowns, portfolios, trip or event highlights, and any numbered list of short clips, with or without a short talking-head intro.
- **Not for a talking head that runs the whole video with a checklist:** use reel-headline-frame.
- **Not for fast beat montages with big titles:** use reel-travel-montage or reel-type-stack.
- **Not for screen tutorials:** use reel-screen-callouts.

## Inputs
- **Required:**
  - 1-9 of the user's own clips (MP4 / MOV), each with a start time and a short, true label.
  - A short, true title.
- **Optional:**
  - A talking-head intro (video + voice) and how many seconds of it to use; English speech gets captions.
  - A stat per example, typed by the user (never generated).
  - A music bed the user is allowed to use (cuts snap to its beats).
- **Best footage:** clips with the subject near the centre; they are cover-cropped to a 940x1100 window, so wide shots lose their sides.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** a missing font falls back to a bold sans with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR` to use it instead.
- **First run:** with an intro, the first transcription downloads the faster-whisper `small.en` model, about 0.5 GB.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set each example's `src` and `ss` (start second), the `intro` files, and `music`. Use absolute paths, or paths relative to the plan file.
3. Write the title and labels from what the clips really show. Leave `stat` empty unless the user typed a real one.
4. With an intro, run a preview once and read `WORK/out/words.json` to end `intro.seconds` just after a word.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/talk_cards.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (up to 8 frames)
```
Open the image and check that:
- The title is fully visible and clear of the pill row.
- Each clip shows its subject inside the window (not cut off at the sides).
- The labels are readable (long ones end in `...`).
- The intro ends on a word, not mid-word, and shrinks cleanly into the window.

If something is wrong, fix it (`ss`, shorter labels or title, `intro.seconds`) and preview again.

## 3. Render and verify
```
python scripts/talk_cards.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8              # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1 (with a music bed or clip sound).
- **Length:** the intro plus about `seconds_per` per example (cuts move to the nearest beat).
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Title, labels, stats and captions are only true text:** what the clips show, what the speaker says, or facts the user gave. Never invent numbers, stats, prices, results, names or follower and view counts.
- **Do not name people in the clips** unless the user did.
- **Clips must be the user's own** (or ones they may publish).
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **`examples.window`:** `x` 70, `y` 485, `w` 940, `h` 1100, `r` 40, `border` 3.
- **`examples.title`:** `y` 290, `size` 86, `max_lines` 2. **`examples.pill`:** `h` 92, `size` 46, `pop`, `open`, `max_w`.
- **`examples.cut`:** `zoom_from` 1.07, `flash` 0.18, `push` 0.04. **`examples.dots`**, **`examples.stat`**.
- **`examples.intro`:** `shrink` 0.4 s, `top_dim`. **`examples.caption`:** `y`, `size` 62, `max_words` 3.
- **Timing:** `seconds` 3.0 per example, `snap` 0.35 s (max beat shift), `min_seconds` 1.2.
- **Audio:** `music_db` -8, `music_under_db` -22 (under the intro), `sfx` (default `assets/sfx/*.wav`), `sfx_for` (cut, intro_out -> whoosh; pill -> click), `lufs` -14.
- Another style file can be used with `"style": "my_style.json"` in the plan.

## Limits
- Clips are cover-cropped to the window; wide shots lose their sides.
- Clip sound is off unless the plan sets `clip_db`.
- The intro length is set by hand; captions show only during the intro.
- At most 9 examples. Stats are never generated.
- Beat detection can drift on soft songs.
- Tested end to end on Windows once, on 3 phone clips plus one talking-head intro (about 3 min render with other jobs running). macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`clip not found: ...`:** a `src` path is wrong; use an absolute path or one relative to the plan.
- **`note: the title reaches the pill row; shorten it`:** use fewer words or a smaller `title.size`.
- **`note: beat detection failed, cuts not snapped`:** the music file could not be analysed; cuts use `seconds_per` as is.
- **A clip shows black or the wrong moment:** `ss` is past the clip's end or wrong; check its length.
- **The intro cuts mid-word:** end `intro.seconds` just after a word's `t1` in `out/words.json`.
- **`font '...': none of [...] found - using ...`:** install Segoe UI (or Arial / DejaVu Sans), or drop a `.ttf` into `assets/fonts/`.

## Done checklist
- [ ] The title, labels, stats and captions are true: shown in the clips, spoken, or given by the user.
- [ ] The preview sheet was checked: title clear, subjects inside the window, labels readable.
- [ ] The render is a new file (`_vN`) and measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The clips, music and sound effects are ones the user may publish.
