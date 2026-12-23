---
name: reel-manifesto
description: Build a quiet cinematic "manifesto" reel (9:16, music only, no voice) - small centred white sentences fading in word by word on near-black cards (italic serif emphasis words), alternating with desaturated cool-graded footage framed by HUD corner brackets, a mono "01 / LABEL" tag, running timecode and rec dot, letterbox bars, dips to black, slow push and film grain; plus a lyric mode (one small word at a time, or a big italic serif title, over footage with no HUD) for the user's own words. Needs the user's clips, a few short true sentences and a song they may use. Use when someone wants a founder or mission story, a brand-story edit, a cinematic event recap or an own-words lyric-style reel.
---

# Manifesto

Quiet cinematic edit: short sentences on black cards, then graded footage with HUD brackets, letterbox and grain, all on a music bed.
See `examples/preview.jpg` for the look (top row: manifesto, bottom row: lyric mode) and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** founder stories, mission statements, "why we build" reels.
- **Use for:** cinematic event or project recaps carried by a few sentences.
- **Use for lyric mode:** the user's own words appearing one at a time over footage, or big italic title words.
- **Not for talking heads or voice-over:** there is no voice track; use reel-editorial-serif or reel-glow-studio.
- **Not for fast beat-cut montages:** use reel-travel-montage or reel-anchor-word. Bold stacked text over clips: reel-type-stack. Fact-heavy explainers: reel-fast-doc.

## Inputs
- **Required:**
  - The user's clips (MP4 / MOV / M4V / MKV / WEBM). Each is cover-cropped to 9:16 (`cx` picks the horizontal crop of landscape clips), so frame subjects near the centre. Calm, steady shots suit the look.
  - Text: 3-6 short true sentences (about 4-10 words each). For lyric mode: words the user wrote themselves.
  - A song the user owns or has a licence for. Without `music` the render is silent apart from any SFX (a warning is printed).
- **Optional:** a HUD label per shot, emphasis words, SFX (`whoosh` / `suspense`) at item starts.
- **Length:** the sum of the item lengths; tested at 12 s (manifesto) and 8.8 s (lyric).

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** light sans for sentences, an italic serif for emphasis and titles, a mono font for the HUD. A missing font falls back to a similar one with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR` to use it instead.
- **No transcription:** this skill does not use Whisper.

## 1. Write the plan
1. Copy `examples/plan_demo.json` (manifesto) or `examples/plan_lyric.json` (lyric) to a work folder, for example `WORK/plan.json`.
2. Set `footage_dir` (or absolute `src` paths), each shot's `ss`, and `music`. Relative paths resolve from the plan file.
3. Write the sentences with the user: true, short, one idea per card. Mark one or two emphasis words per card.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/manifesto.py WORK/plan.json --preview    # WORK/out/preview_sheet.jpg (one still per item)
```
Open the image and check that:
- Every sentence is fully on screen (it wraps at 80% of the width) and the emphasis is on the right words.
- Overlay text is not on faces; HUD labels are correct.
- Each shot shows the intended moment and crop.

If something is wrong, fix it (`ss`, `cx`, `y`, item lengths) and preview again.

## 3. Render and verify
```
python scripts/manifesto.py WORK/plan.json              # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8           # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1 (the music is normalised with the mix).
- **Length:** must equal the sum of the item lengths.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Sentences and labels must be true** for the user and the footage. Never invent numbers, names, quotes, places, results or follower and view counts.
- **Lyric mode uses only words the user wrote.** Never put song lyrics on screen, not even from the song in the music bed.
- **Do not name people in the footage** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. Never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, map art, brand or copy.

## Style knobs (`style.json`)
- **`grade`:** `sat` 0.55, `contrast` 1.12, `lift` -10, `tint` [236, 250, 255], `vignette` 0.55, `grain` 6.
- **`text`:** `size` 54, `word_s` 0.11 (delay between words), `lead` 0.15.
- **`hud`:** `margin`, `len`, `width`; **`letterbox`** 150 px; **`dip_s`** 0.25.
- **`lyric`:** `size` 48, `title_size` 170.
- **Other:** `fonts`, `colors` (bg, text, hud, rec), `sfx` (default `assets/sfx/*.wav`), `sfx_db` -16, `lufs` -14.

## Limits
- Music only; no voice-over track. No beat sync: item lengths are fixed seconds.
- Not implemented: map / route animation, data-grid outro, logo build.
- The text is small by design (54 px); raise `text.size` or an item's `size` for small phones.
- Every clip is read into memory before rendering; many long shots use a lot of RAM.
- Tested end to end on Windows with real phone clips (12 s manifesto at -13.8 LUFS, 8.8 s lyric at -14.0 LUFS). macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`no frames from <path>`:** wrong `footage_dir` / `src`, or `ss` past the end of the clip.
- **`audio not found, skipped: ...`:** the music path is wrong; it resolves from the plan file's folder.
- **`warning: no music in the plan`:** add `music` with `path` and `start`.
- **A sentence runs off the bottom:** too many words or `size` too big; split it into two cards.
- **Emphasis not applied:** matching ignores case and a trailing `.` or `,` only; list a word ending in `?` with the `?`.
- **`font '...': none of [...] found - using ...`:** install the font or drop a `.ttf` into `assets/fonts/`.

## Done checklist
- [ ] Every sentence and label is true; lyric-mode words were written by the user (no song lyrics).
- [ ] The preview sheet was checked: text fully on screen, emphasis right, shots show the intended moments.
- [ ] The render is a new file (`_vN`), its length is the sum of the items, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
