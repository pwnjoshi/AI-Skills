---
name: reel-call-showcase
description: Build a 9:16 call / website showcase reel on a dark green background - two rounded webcam panels with name tags on top, a browser-framed panel below (traffic-light dots, address bar) that scrolls a full-page screenshot in eased moves or plays a screen recording, word-timed captions at the top (white sans + green serif-italic accent words), a green active-speaker ring driven by voice loudness, click SFX on each scroll move, optional music bed, -14 LUFS. Needs a host cam video, a full-page screenshot or screen recording, and the voice (or the host video's audio). Use when someone wants a website / app walkthrough on a call, a client or mentor review call, a "we built this" founder clip or a portfolio site tour with a co-host.
---

# Call + website showcase

Two webcam tiles side by side on top, a browser window below scrolling the user's site, and short captions with green italic accent words.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** someone talking about a website or app on camera (alone or with a guest) who has a tall screenshot or a recording of it; call-style "let me show you" clips.
- **Not for a site showcase without a face:** use `reel-device-showcase`.
- **Not for a tutorial with zooms and boxes on the screen:** use `reel-screen-callouts`.
- **Not for a two-person conversation without a screen:** use `reel-podcast-clip`.

## Inputs
- **Required:**
  - A host cam video, already cut. It plays from second 0 (there is no start key). The tile is 489x611 and cover-cropped, so keep the face centred; landscape webcam footage loses its sides.
  - The screen: a tall full-page screenshot (PNG / JPG; tall pages scroll best) or a screen recording (MP4 / MOV, cover-cropped to the panel, plays from 0 at normal speed).
  - The voice (or the host video itself). Its length sets the reel length.
- **Optional:** a guest cam video (for a real call, both cams and the voice must be in sync), address-bar text, name tags, accent words, a music bed the user is allowed to use.
- **No guest?** Use the host clip again with `mirror` and `tint`, and tag it "Guest (placeholder)". Never present it as a real second person.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** a missing font falls back to a bold sans with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.
- **First run:** the first transcription downloads the faster-whisper `small.en` model, about 0.5 GB.
- **Demo page:** `python scripts/make_page.py` draws a placeholder page to `assets/demo/page.png` (used by the example plan).

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Set `voice`, the two `cams` and `screen.src`. Use absolute paths, or paths relative to the plan file.
3. Run a preview once. This writes the transcript to `WORK/out/words.json`.
4. Pick `accent` words the speaker really says (single words, as transcribed).
5. Time the `scroll` keys to when the speaker talks about that part of the page.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/showcase.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (6 stills)
```
Open the image and check that:
- Faces are centred in their tiles and not cut at the eyes; name tags are right.
- Captions are readable and inside the frame.
- The part of the page in view matches what is being said.

If something is wrong, fix it (scroll keys, accent words, a better-framed cam clip) and preview again.

## 3. Render and verify
```
python scripts/showcase.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8            # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** must match the voice (or `seconds`).
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Captions are the speaker's real words;** name tags and the address bar show only what the user gives. Never invent numbers, names, quotes, clients, results or follower and view counts.
- **Do not name the person on screen** unless the user did. A mirrored placeholder guest keeps a "placeholder" tag.
- **Only show sites the user owns or may show,** with no private data, keys or tokens visible.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, site, brand or copy.

## Style knobs (`style.json`)
- **Colours:** `bg` dark green, `text` white, `accent` green (captions and speaker ring), `chrome` (browser bar).
- **`layout`:** `margin` 40, `gap` 22, `cam_aspect` 1.25, `cam_y` 330, `bottom` 60, `radius` 34, `browser_bar` 70; optional `speaker_threshold` (default 0.08).
- **`captions`:** `y` 150, `size` 70, `max_words` 4 (a group also ends at . , ? !).
- **Fonts:** `sans`, `accent` (serif italic), `ui`. **Audio:** `sfx.click`, `sfx_db` -14, `lufs` -14.

## Limits
- The speaker ring follows one voice track; it cannot tell two speakers apart (split the call audio and flag one cam as `speaker`).
- No cursor and no zoom on page regions; a screen recording does not scroll (scroll keys still add clicks).
- Exactly two cam slots; cams cannot start mid-file.
- A screenshot shorter than the panel is padded with its bottom edge colour.
- English transcription only.
- Tested end to end on Windows with a synthetic presenter and a drawn page, and once on a real talking-head take. A real two-person call is untested. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`input not found: ...`:** a cam, screen or voice path is wrong. Relative paths start from the plan's folder.
- **Accent word not green:** it must be one word exactly as transcribed (check `out/words.json`), not a phrase.
- **Captions run off the sides:** lower `captions.size` or `max_words`.
- **`KeyError: 'db'`:** the `music` object needs `path`, `start` and `db`.
- **First preview is slow:** Whisper transcribes the voice once (cached afterwards), and the preview renders frames up to 90% of the length.

## Done checklist
- [ ] Every caption, tag and the address text is real or given by the user.
- [ ] The preview sheet was checked: faces framed, captions inside the frame, the page part matches the words.
- [ ] The render is a new file (`_vN`), its length matches the voice, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
