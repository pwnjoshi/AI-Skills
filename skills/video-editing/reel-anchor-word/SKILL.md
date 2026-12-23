---
name: reel-anchor-word
description: Build a 9:16 "anchor word" reel (music only) - one word locked in the same spot for the whole video while the background cuts on every music beat through the user's clips with colour, duotone orange/green/pink, mono and red-mono looks, plus a design-tool selection box, a giant cropped word, an echo trail, a 4x4 contact grid, a scrolling repeated-word wall and rotating text rings, ending on a question card built around the same word. Needs 3+ of the user's clips, one word, an end question containing it and a song with a clear beat. Use when someone wants a "what will you build today?" style hook, an event or brand montage around one idea, or a short CTA reel.
---

# Anchor word

One word stays fixed at the centre while the footage behind it cuts on every beat through graphic treatments, ending on a question built around that word.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** short hook or CTA reels around one idea ("build", "create", "ship"), and event or project montages where one word ties the clips together.
- **Not for several different text lines:** use reel-type-stack or reel-fast-doc.
- **Not for calm, sentence-driven stories:** use reel-manifesto.
- **Not for recap montages with titles and transitions:** use reel-travel-montage.
- **Not for talking heads:** use reel-word-stacks or reel-kinetic-redwhite.

## Inputs
- **Required:**
  - 3+ of the user's clips (MP4 / MOV / M4V / MKV / WEBM); 4+ to fill the contact grid with variety.
  - One word, no spaces. Up to about 11 letters fits at 150 px; longer words run off the sides (no auto-fit).
  - An end question containing the word that is true for the user (for example "what will you build today?").
  - A song with a clear beat that the user may use, and the second to start it at.
- **Optional:** a small handle or URL line on the end card, only if the user gives one.
- **Best footage:** busy, textured shots. Clips are cover-cropped to 9:16 (`cx` sets the crop); keep faces away from the centre band where the word sits.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** the word uses Segoe UI Black (then Arial Black / Arial Bold / DejaVu Sans Bold), the giant word Impact (then Anton / Bebas Neue). Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `footage_dir` (or absolute clip paths) and `music`.
3. Choose the word and the end question with the user. Give each segment a clip, start second `ss`, `beats` (2 is the usual rhythm) and a treatment.
4. Keep the sum of segment beats plus end-card beats inside `max_seconds`, or the end card is cut short.

Segment kinds: plain shot (any `treat`), `"select": true` (selection box), `"fx": "giant"`, `"echo"`, `"grid"` (needs `clips`), `"wall"` and `"ring"` (no clip). All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/anchor.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (one still per segment)
```
Open the image and check that:
- The word is fully inside the frame and readable on every background.
- No face is hidden behind the word.
- The giant word reads, and the end card shows the full question.

The preview needs beat detection and reads every clip, so it takes a minute or two. Fix clips, treatments, `cx` or order, then preview again.

## 3. Render and verify
```
python scripts/anchor.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8          # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** the last `cuts` value printed at the start, at most `max_seconds`.
- **Frames:** look at the frame sheet; the end card must be in the final frames.

## Rules
- **The word and question must be true for the user.** Never invent claims, numbers, names, quotes, follower or view counts, or CTAs (no "comment X" unless the user will act on it).
- **Do not name the people in the footage** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. Never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **Word:** `word.size` 150, `word.y` 0.5 (fraction of the height).
- **Colours:** `orange`, `pink`, `cream`, `green_dk`, `ink`, `white`. They drive every duotone and the end card.
- **Fonts:** `word`, `giant`, `mono` (handle line).
- **Audio:** `sfx` (default `assets/sfx/*.wav`), `sfx_db` -14, `lufs` -14.

## Limits
- One word only; no auto-fit for long words.
- No person cut-outs or masks (no segmentation).
- Cuts follow detected beats; songs without a clear beat give uneven cuts.
- Treatments are fixed looks; there are no per-segment colour pickers in the plan.
- Tested end to end on Windows with one set of real phone clips (13 s demo, -13.9 LUFS). macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`music not found` / `IndexError` near `grid = ...`:** the song path is wrong, or there is no detectable beat at that start. Fix the path or move `music.start`.
- **End card missing or short:** the segments use up `max_seconds`; remove segments or raise `max_seconds`.
- **`KeyError` on a treatment:** `treat` must be one of `color`, `mono`, `orange`, `green`, `pink`, `redmono`.
- **`no frames from <path>`:** wrong `src`, or `ss` is past the clip's end.
- **Word runs off the sides:** use a shorter word or lower `word.size`.

## Done checklist
- [ ] The word and end question are true for the user.
- [ ] The preview sheet was checked: the word is readable everywhere and covers no face.
- [ ] The render is a new file (`_vN`), measures -14 LUFS ±1 and ends on the full question card.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
