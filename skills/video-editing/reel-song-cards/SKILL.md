---
name: reel-song-cards
description: Turn an already-cut 9:16 talking-head video plus voice into a "song cards" reel - moody warm lamp-lit grade, a fixed title on top (*word* in warm cream), square cover cards (generated gradient + shape + typed title, or the user's own image) with a song name + artist line and live equalizer bars that pop in beside or above the head on spoken words, stacking into a pile or replacing each other, small soft word-timed captions at the bottom; pop/whoosh SFX, -14 LUFS. Use when someone wants a "songs for your next reel", playlist, recommendations or "my top 3 ..." talking-head reel with a card per item.
---

# Song cards

Warm, lamp-lit talking head with a fixed title; a cover card per item pops in beside the head on its spoken word and the cards pile up.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** song or playlist recommendations, "my top 3 ..." lists (books, tools, places) with one card per item, and calm talking heads that need a visual per item.
- **Not for raw, uncut takes.** Cut fillers and pauses first (for example with reel-paper-lime); this renderer does not.
- **Not for numbered checklists with a black frame:** use reel-headline-frame. For full-frame photos while talking use reel-editorial-serif.
- **Not for showing clips:** use reel-examples-breakdown.

## Inputs
- **Required:**
  - A cut talking-head video (MP4 / MOV) with English speech, portrait preferred.
  - One card per item: the spoken word it lands on, a name, and optionally an artist / sub-line.
- **Optional:**
  - A separate voice file (otherwise use the video's audio file).
  - A title (`*word*` in cream), a small tag on the covers (for example `sample music`).
  - The user's own cover images (centre-cropped to a square); otherwise a cover is generated from the name.
  - A music bed the user is allowed to use.
- **Best footage:** the head on one side of the frame, leaving room for cards on the other side.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** a missing font falls back to a bold sans with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR` to use it instead.
- **First run:** the first transcription downloads the faster-whisper `small.en` model, about 0.5 GB.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `video` and `voice`. Use absolute paths, or paths relative to the plan file.
3. Run a preview once. This writes the transcript to `WORK/out/words.json`.
4. Fill `cards` with the real item names, each anchored on a word the speaker actually says.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/talk_cards.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (up to 8 frames)
```
Open the image and check that:
- The cards sit beside the head and do not cover the face.
- The title is fully visible and the cards do not touch it.
- Long names are readable (they shrink, then end in `...`).
- Each card lands on the right word.

If something is wrong, fix it (face `cx` / `cy`, `position`, `mode`, shorter names, `nth`) and preview again.

## 3. Render and verify
```
python scripts/talk_cards.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8              # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** must match `seconds` (or the voice).
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Card names, the title and captions are only true text:** real song / item names the user gave, or the speaker's words. Never invent numbers, results, names, quotes or follower and view counts.
- **Do not name the person on screen** unless the user did.
- **Covers:** use generated covers or the user's own images. Never paste real album art, logos or brand marks the user may not publish.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. Recommending a song is not the same as being allowed to use it as the bed. If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **`songs.grade`:** `darken`, `gamma`, `warm` (R, G, B gains), `desat`, `lift`, `vignette`, `lamp` (position), `lamp_color`, `lamp_alpha`.
- **`songs.title`:** `y` 215, `size` 74, `max_lines` 2, `top_dim`. **`songs.caption`:** `y` 1545, `size` 44, `max_words` 4.
- **`songs.card`:** `w` 360, `r`, `pop`, `from_scale`, `enter_rot`, `rest_rot`, `max_visible` 3, `depth_dy` / `depth_dx` / `depth_dark` (the pile), `exit`, `fly`, equalizer `eq_*`.
- **`songs.position`:** `side` (default) or `above`. **`cover_palettes`:** gradient pairs for generated covers.
- **Audio:** `sfx` (default `assets/sfx/*.wav`), `sfx_for` (card -> pop, card_out -> whoosh), `sfx_db`, `lufs` -14.
- Another style file can be used with `"style": "my_style.json"` in the plan.

## Limits
- The face box is fixed; there is no tracking. If the head moves to the card side, the card covers the ear or shoulder.
- Cards sit in front of the head (no segmentation).
- Long names shrink to 24 px, then end in `...`.
- Generated covers are abstract placeholders, not real artwork.
- `above` falls back to `side` with a warning when the band between the title and the forehead is too small.
- English transcription only.
- Tested end to end on Windows with one real 12 s take (1.5-2.5 min render). macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`"word" is said 0 time(s) in the voice, not 1. Spoken: ...`:** use a word from that list, spelled as transcribed, or set `nth`.
- **`warning: a card on "..." has no song name; skipped`:** every card needs `song`.
- **`warning: only N px between the title and the head ...`:** `above` does not fit; it uses `side` instead. Shorten the title or use `side`.
- **A card covers the face:** set `face.cx` to the real face centre; cards go on the side away from the face.
- **`font '...': none of [...] found - using ...`:** install Segoe UI / Georgia (or Arial / DejaVu), or drop a `.ttf` into `assets/fonts/`.

## Done checklist
- [ ] Every card name, the title and the captions are true or spoken; covers are generated or the user's own.
- [ ] The preview sheet was checked: cards clear of the face and title, each card on its word.
- [ ] The render is a new file (`_vN`), its length is right, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music bed and sound effects are ones the user may publish.
