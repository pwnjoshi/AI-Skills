---
name: reel-kinetic-redwhite
description: Turn an already-cut 9:16 talking-head video plus its voice into a kinetic red/white reel - big rotating, scaling slab words (red, white or black slabs, or red outline) that pop in on spoken words, punch zooms and slow pushes, repeated cropped face panels (3 horizontal strips or a 2x2 grid), colour / mono / red-pop / duotone treatments, white flash cuts, uppercase word-timed captions with the active word in red, whoosh + pop SFX, -14 LUFS. Needs the cut video (+ voice) and short "spoken word -> BIG TEXT" beats; music optional. Use when someone wants a bold opinion hook, a punchy one-claim talking head, a myth-busting take or a short CTA reel.
---

# Kinetic red/white

Red, white and black slab words punching onto a talking head, with face-panel cut-ups and mono / red-pop / duotone looks.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** short punchy talking-head takes (10-40 s) with 3-8 strong words to slam on screen; hooks and opinion reels where energy matters more than reading.
- **Not for raw, uncut takes.** Cut fillers and pauses first; this renderer does not cut (output length = voice length).
- **Not for calm or long explanations:** use reel-editorial-serif or reel-headline-frame.
- **Not for huge multi-colour stacks or number slams:** use reel-word-stacks. Tool lists: reel-ui-explainer. Hindi speech: reel-hindi-captions (this one transcribes English only).

## Inputs
- **Required:**
  - A cut 9:16 talking-head video (MP4 / MOV) with English speech.
  - Big-word beats, each tied to a word the speaker actually says. Keep each line to 1-2 short words (230 px font; long words run off the sides).
- **Optional:** a separate voice file (otherwise the video's audio is used), a music bed the user is allowed to use.
- **Best footage:** portrait, face roughly centred, steady head, good light. Landscape is centre-cropped. There is no face tracking: the face box is set by hand.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** Impact for the slabs, Segoe UI Black for captions; missing fonts fall back (Anton, Bebas Neue, Arial Bold, DejaVu Sans Bold) with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.
- **First run:** the first transcription downloads the faster-whisper `small.en` model, about 0.5 GB.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `video` and `audio` (absolute, or relative to the plan file). Set `face` from a real frame.
3. Run a preview once. This writes the transcript to `WORK/out/words.json`.
4. Write one beat per big word, anchored on the exact spoken word (`from`), in spoken order. Mix layouts: full colour punch -> 3 strips mono -> full red-pop push -> 2x2 duotone -> full mono punch works well.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/kinetic.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (one still per beat)
```
Open the image and check that:
- Slab words are not over the eyes or mouth.
- Panels show the face, not the forehead or chin.
- Nothing is cut off at the sides and captions are readable.
- Each word appears on the right beat.

If something is wrong, fix the face box, `y`, `rot`, text length or anchors and preview again.

## 3. Render and verify
```
python scripts/kinetic.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8           # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** must match the voice.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **On-screen text says only what the speaker says,** or facts the user gave and confirmed. Never invent numbers, names, quotes, results or follower and view counts.
- **Do not name the person on screen** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music and SFX:** use only music the user owns or has a licence for; leave `music` out otherwise. The bundled SFX are synthesised and free to use.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **Colours:** `colors.red` / `white` / `black`.
- **`kinetic`:** `size` 230, `pop_in_s`, `overshoot`, `spin_in_deg`, `stagger_s`, `slab_pad`, `y` 0.2.
- **`captions`:** `enabled`, `y` 0.8, `size` 74, `max_words` 3, `active` colour.
- **Camera / layouts:** `zoom.default`, `zoom.punch_ease_s`, `panels.gap`, `panels.slide_s`, `flash_s`.
- **`treatments`:** `mono_contrast`, `redpop_hue_width`, `redpop_min_sat`, `duotone`, `grain`.
- **`face`:** default `cx/cy/h`. **`audio`:** `lufs` -14, `music_db`, `whoosh` / `pop` files and dB.
- Another look: `--style other.json` (relative SFX paths resolve beside that file, then in the skill folder).

## Limits
- The face box is manual; a moving head drifts out of panel crops and zoom centres.
- No 3D text, no background-removed cut-out scenes, no visual timeline.
- Red-pop keeps only strong reds, so skin turns grey. Captions are at most 3 uppercase words.
- English transcription only.
- Tested end to end on Windows with one real 15 s take and a synthetic 10 s demo (10.0 s, -14.7 LUFS). macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`beat word 'X' not found in transcript: [...]`:** the word is not spoken, or Whisper spelled it differently (numbers). Pick a word from the printed list; beats must be in spoken order.
- **Wrong timings after swapping the voice:** run with `--retranscribe` or use a new work folder.
- **`IndexError` on a `grid2x2` beat:** `panel_treatments` needs 4 entries. **`KeyError: 'treatment'`:** every beat needs `treatment`.
- **Panels show forehead or neck, zooms drift off the face:** fix `face.cx/cy/h` from a real frame.
- **`font 'heavy': none of [...] found`:** install Impact (or Anton), or drop a `.ttf` into `assets/fonts/`.
- **`audio not found, skipped: .../assets/sfx/...`:** run `python scripts/gen_sfx.py`.

## Done checklist
- [ ] Every big word and caption is something the speaker said, or a fact the user gave.
- [ ] The preview sheet was checked: no slab over the eyes, panels on the face, each word on its beat.
- [ ] The render is a new file (`_vN`), its length matches the voice, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
