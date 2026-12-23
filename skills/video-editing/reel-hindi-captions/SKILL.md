---
name: reel-hindi-captions
description: Turn an already-cut 9:16 talking-head video plus its voice into a Hindi / Hinglish vlog caption reel - bold 2-4 word Devanagari captions in the lower third (white, dark stroke, soft shadow) with one key word popping into a tilted yellow box (or turning yellow), a small dark title pill on top, optional warm vlog grade and a soft pop, -14 LUFS mix. Devanagari is shaped correctly (matras, conjuncts) through ffmpeg drawtext + harfbuzz. Exact mode times the user's typed lines to the speech (reliable); auto mode transcribes with a multilingual faster-whisper model ("small" by default, configurable); roman mode keeps Latin text. Use when someone wants Hindi or Hinglish captions on a vlog or talking-head tip, translated Devanagari captions on English speech, or a Devanagari subtitle reel.
---

# Hindi / Hinglish captions

Bold Devanagari word-group captions with one yellow key-word box, a small title pill and a warm vlog grade.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** Hindi or Hinglish talking heads and vlogs where the user can type what is said (exact mode).
- **Use for:** Hindi translation captions over English speech (label them as a translation when posting).
- **Not for English-only captions:** use reel-paper-lime or reel-editorial-serif.
- **Not when per-word karaoke or graphics are needed:** use reel-ui-explainer, reel-story-yellow or reel-kinetic-redwhite (English).
- **Not for raw, uncut takes.** Cut fillers and pauses first; this renderer removes nothing.

## Inputs
- **Required:**
  - A cut 9:16 talking-head video (MP4 / MOV). The render length is the voice length (or `seconds`).
  - Best: the exact lines the speaker says, in order, in Devanagari, Hinglish or Latin, each about 60 characters or less. `*word*` marks the yellow key word; `5.2 | line` pins a line's start.
- **Optional:**
  - A separate voice file (otherwise use the video's audio file).
  - A small top title (about 40 characters or less).
  - A music bed the user is allowed to use.
- **Framing:** captions sit at a fixed y of 1330 px (chest height for a centred face). If the face is low, move `caption.y`. Landscape is centre-cropped.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages (including `fonttools`), writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`. It also checks that ffmpeg has the `drawtext` filter and that a Devanagari font is installed.
- **Fonts:** the first installed font from `style.json` `fonts.devanagari` is used (Nirmala UI on Windows, Kohinoor / Devanagari MT on macOS, Noto Sans Devanagari or Lohit on Linux: `sudo apt install fonts-noto-core`). Or put a Devanagari `.ttf` in `assets/fonts/` or set `FONT_DIR`. In a `.ttc` the first face named Bold is picked; override with `font.face_index`.
- **Whisper model:** every mode runs a multilingual faster-whisper model once for timing. The default is `small` (about 0.5 GB, downloaded on first use, then cached). Change it with plan `"whisper_model"`, env `HINDI_WHISPER_MODEL`, or `timing.whisper_model` in `style.json` (`medium` / `large-v3` are better for real Hindi but slower). English-only `*.en` models are refused.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `video` and `voice`. Use absolute paths, or paths relative to the plan file.
3. Ask the user to type the exact lines (do not guess Hindi from audio). Split lines at natural pauses and mark one `*key*` word per line.
4. Add a `title` only if it is true for the video.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/hindi.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (up to 8 labelled stills)
```
Open the image and check that:
- Matras and conjuncts are correct (ि sits before its consonant, conjuncts join).
- No caption sits over the mouth, and nothing is wider than the frame.
- The right line shows at each labelled time (also read the printed `chunks:` list).
- The title pill is readable.

If lines come early or late, add pins (`5.3 | ...`) at sentence starts and preview again.

## 3. Render and verify
```
python scripts/hindi.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8         # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** must match the voice.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Captions say what the speaker says,** or a faithful translation labelled as such when posted. Never invent numbers, prices, results, names, quotes or follower and view counts.
- **Do not name the person on screen** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for (about -22 to -24 dB under the voice). If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **Fonts:** `fonts.devanagari` (search order), `font.face_index` (`{"Nirmala.ttc": 1}` style override).
- **Colours:** `colors.text / stroke / shadow / key_box / key_text / key_color / title_*`.
- **`caption`:** `y` 1330, `size` 92, `min_size` 60, `max_w` 0.9, `max_words` 4, `stroke`, `shadow_*`, `highlight` (box / color), `box_pad`, `box_radius`, `box_tilt`, `enter`, `key_pop`, `hold_last`, `lead`.
- **`title`:** `y`, `size`, `pad`, `bg_alpha`, `fade`. **`grade.warm`:** r / g / b, lift, gamma, sat, vignette.
- **`timing`:** `merge_gap`, `punct_gap`, `language_exact`, `language_auto`, `whisper_model`. `stop_hi` (Hindi stop words for the auto key pick).
- **Audio:** `sfx.pop` (default `assets/sfx/pop.wav`), `sfx_db.pop` -27, `lufs` -14.

## Limits
- Exact timing is an estimate (about 0.5 s drift on long sections); pins fix it. No per-word karaoke: the caption shows whole and only the key word pops.
- Auto transcription of real Hindi speech is not well tested; whisper `small` may write Urdu script, Latin or phonetic text. Prefer exact mode.
- Fixed caption height, no face tracking. Only fonts with Devanagari glyphs work; emoji are dropped with a warning.
- Tested end to end on Windows (Nirmala UI) with an 11.3 s English take and translated lines. CI also runs its preview on Linux (Noto Sans Devanagari) and macOS (Kohinoor, with Homebrew `ffmpeg-full`).

## Troubleshooting
- **`... has no Devanagari glyphs` / `devanagari MISSING`:** install a Devanagari font (see Setup) or drop one into `assets/fonts/`.
- **`ffmpeg drawtext failed` / `ffmpeg drawtext MISSING`:** use an ffmpeg build with libfreetype and libharfbuzz. On macOS, Homebrew's plain `ffmpeg` lacks them: `brew install ffmpeg-full` and put `$(brew --prefix ffmpeg-full)/bin` first in `PATH` (`scripts/setup.sh` does this). Ubuntu's `apt` ffmpeg and the Windows gyan.dev builds include them. Shaped fonts are cached in `WORK/out/_shape/`.
- **`... is an English-only whisper model`:** set `whisper_model` to `small`, `medium` or `large-v3`.
- **`warning: only N/M letters ... are Devanagari`:** auto mode heard Latin or Urdu; switch to exact mode with typed lines.
- **`pinned times must increase ...` / `a pinned line starts after the end`:** fix the pin seconds. `sync 'segments' needs one line per whisper segment`: counts differ, `chars` is used instead.
- **`caption ... wider than the frame` / `was cut at the shaping canvas edge`:** shorten the line or add a comma to split it.
- **`no glyph for ...; dropped`:** remove emoji or symbols.

## Done checklist
- [ ] Every caption is what the speaker said (or a labelled translation) and every title is true.
- [ ] The preview sheet was checked: Devanagari shaped correctly, nothing cut off or over the mouth, lines on time.
- [ ] The render is a new file (`_vN`), its length matches the voice, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
