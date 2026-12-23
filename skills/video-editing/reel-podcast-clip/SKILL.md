---
name: reel-podcast-clip
description: Build a 9:16 two-person podcast clip from two camera videos (one per speaker) or one wide video with two crop boxes, plus the mixed audio. Layouts - "stack" (A top, B bottom, a divider with a show-name pill, the active speaker gets a yellow / cyan glow border while the listener dims), "active" (full frame on whoever talks, hard cuts on turns) and "auto" (stack, punching to full frame on long turns). Turns come from one mic track per speaker or typed turns - there is no speaker detection from one mixed track. Word-timed 2-4 word captions coloured by speaker, name tags, optional progress bar, -14 LUFS mix. Use when someone wants a podcast, interview, panel or two-person conversation clip for Reels, Shorts or TikTok.
---

# Podcast clip

Two speakers stacked or cut between, the active one glowing, captions in the speaker's colour.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** a two-person conversation, interview or panel excerpt with both people on camera.
- **Use for:** one wide shot of two people (crop boxes), or two separate cameras.
- **Not for one speaker with b-roll:** use reel-split-cam. One speaker with big claims or hooks: reel-word-stacks.
- **Not for three or more speakers:** only A and B are supported.

## Inputs
- **Required:**
  - Camera A (or one wide video with both people), and either camera B or a crop box per speaker for the wide video.
  - Audio: a mixed track, or camera A's / the wide video's own sound. English speech for the captions.
- **Required for `active` and `auto`:** speaker turns - one mic track per speaker (both, never just one), or typed turns. Without turns only `stack` works (captions coloured as A, no glow).
- **Optional:** name tags (about 24 characters), a show title (about 34; it must fit the pill), a progress bar, a music bed the user is allowed to use.
- **Sync and framing:** sync cameras with their start seconds (`ss`). A face height around 0.42 suits most shots. Sources are never upscaled, so a small box in a 1080p wide shot gets soft at full frame.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** a missing font falls back to a bold sans with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR` to use it instead.
- **First run:** the first transcription downloads the faster-whisper `small.en` model, about 0.5 GB (`WHISPER_MODEL` env changes it).

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `a.video` / `b.video` (or `wide` with boxes) and `audio`. Use absolute paths, or paths relative to the plan file.
3. Run a preview once with `"layout": "stack"`. This writes the transcript to `WORK/out/words.json`, so you can type turns on spoken words.
4. Add turns (`"0-4.2 A, 4.2-9 B"` or `"word | A"` lines) or both mic tracks, then pick the layout.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/podcast.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (one still per turn, punch and cut)
```
Open the image and read the printed turns / shots / punches. Check that:
- Faces are centred in each panel and not cut.
- Captions are not over mouths and do not cross the divider.
- The glow is on the person actually speaking.
- Tags and the pill are inside the frame.

If something is wrong, fix it (`face`, boxes, turns, `punch_min`) and preview again.

## 3. Render and verify
```
python scripts/podcast.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8           # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** must match the audio (or `seconds`).
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Tags, show title and captions must be true.** Use real names only if the user wants them on screen. Never invent guests, titles, quotes, numbers, results or follower and view counts. Label stand-in footage honestly.
- **No diarization:** never claim speakers were detected from one mixed track.
- **Do not name the people on screen** unless the user did, and check that both speakers agree to the clip before posting.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for (quiet, about -24 to -26 dB). If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **Colours:** `a` (yellow), `b` (cyan), caption, tag, pill, divider. **`layout`:** `split`, `divider`, `inactive_dim`.
- **`glow`:** `border`, `layers`, `alpha`, `fade`. **`tags`**, **`pill`** (`max_w`, `top_y`), **`progress.h`**.
- **`captions`:** `size`, `min_size`, `max_words`, `min_words`, `join_gap`, `a_above_div`, `b_from_bottom`, `full_y`.
- **`turns`:** `lead`, `min_shot`. **`energy`** (mic-track turns): `floor_db`, `floor_below_p95`, `margin_db`, `min_hold`, `min_turn`.
- **`auto`:** `punch_min`, `delay`, `end_before`, `grow`, `shrink`. **`zoom.push`**, **`lufs`**.

## Limits
- Exactly two speakers (A / B); fixed framing, no face tracking.
- No speaker detection from one mixed track: type turns or give a mic track per speaker.
- Mic-track turns were checked only on a synthetic test (switches up to 0.15 s late); real crosstalk or laughter can flip turns.
- Captions are whatever whisper hears (overlapping speech becomes one stream). English transcription only.
- Tested end to end on Windows with a one-speaker stand-in (12 s auto-layout demo), not a real two-person podcast. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`"active" layout needs speaker turns ...`:** type turns or give both mic tracks, or use `stack`.
- **`give an audio track for BOTH speakers`:** one `track` alone is refused.
- **`turn ...: "word" is said 0 time(s) ... Spoken: ...`:** pick a word from the printed list or use seconds.
- **`show title "..." is too long for the pill`:** shorten it.
- **`box A ... must lie inside the WxH video`:** boxes are in source pixels after rotation; check the printed size, or use 0-1 fractions.
- **`... has no sound: give the mixed audio track`:** set `audio`.

## Done checklist
- [ ] Names, tags, the show title and captions are true, and the people shown agreed to it.
- [ ] The preview sheet was checked: faces framed, glow on the right speaker, nothing cut off.
- [ ] The render is a new file (`_vN`), its length matches the audio, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music is one the user may publish.
