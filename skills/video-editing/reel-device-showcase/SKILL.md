---
name: reel-device-showcase
description: Build a 9:16 device / website showcase reel with no talking head. "site" mode - brand-colour frame with a soft radial gradient and grid, bold auto-fit title (2 lines max), a desktop browser mockup (traffic-light dots, address bar) and an overlapping phone mockup, both scrolling full-page screenshots with eased moves, pop-in pills and a site-name tag. "launch" mode - darkened b-roll, a monospace title typed with a blinking cursor, then a tilted 2.5D screen card (image or recording) and a caption pill. Click / whoosh / pop SFX, -14 LUFS. Needs full-page screenshots (site) or a screen image plus b-roll clips (launch). Use when someone wants a website or app showcase, a portfolio site reel or an "I shipped X" dev-launch reel.
---

# Device / website showcase

A website in desktop + phone mockups on a brand-colour frame, or a typed mono title and a tilted screen card over b-roll.
See `examples/preview.jpg` for the look (top row site mode, bottom row launch mode) and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** showing a website or web app the user built or may show; portfolio site reels; "I shipped X" posts with b-roll and one screen (launch mode).
- **Not for step-by-step UI tutorials with boxes and zooms:** use `reel-screen-callouts`.
- **Not for a talking head walking through a site:** use `reel-call-showcase` or `reel-split-cam`.
- **Not for many facts on cards:** use `reel-fast-doc`.

## Inputs
- **Site mode (required):** a desktop full-page screenshot (tall PNG / JPG, about 1200-1600 px wide is sharpest). Optional: a mobile full-page screenshot (without it the whole desktop page is shrunk into the phone, with small text).
- **Launch mode (required):** a screenshot or screen recording (MP4 / MOV) for the card, plus 1 or more b-roll clips (cover-cropped and darkened).
- **Text:** a title (60 characters or less), address-bar text, up to 3 pills (about 25 characters each), an optional site-name tag, a hex colour.
- **Optional:** a music bed the user is allowed to use. Length 6-30 s (default 12).
- Transparent PNG areas are flattened onto white.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** a missing font falls back to a bold sans with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.
- **Demo page:** `python scripts/make_page.py` draws a placeholder page to `assets/demo/page.png` (used by the example plans).

## 1. Write the plan
1. Copy `examples/plan_demo.json` (site) or `examples/plan_demo_launch.json` (launch) to a work folder, for example `WORK/plan.json`.
2. Set the screenshot / screen and clip paths. Use absolute paths, or paths relative to the plan file.
3. Write the real title, address, pills and tag; pick the brand colour.

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/showcase.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (up to 8 stills)
```
Open the image and check that:
- The title is not cut with "...", and pills do not run under the phone.
- The right page section is in view at each stop.
- Launch: the mono title is fully typed and the card is readable over the b-roll.

If something is wrong, shorten the text, change the colour or `scroll_moves`, and preview again.

## 3. Render and verify
```
python scripts/showcase.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8            # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1. **Length:** must match `seconds`.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **Only show sites and screens the user owns or may show,** with no private data, keys or tokens visible.
- **Title, pills and tag must be true.** Never invent users, prices, downloads, ratings, results or follower and view counts.
- **Label placeholder or mock pages as such** on screen (the tag or a pill).
- **Do not name people in the b-roll** unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music:** use only music the user owns or has a licence for. If they have none, leave `music` out; never download random tracks.
- **References are for analysis only.** Never copy another creator's footage, music, art, brand or copy.

## Style knobs (`style.json`)
- **`site`:** `bg_gradient`, `bg_edge_dark`, `grid_px` / `grid_alpha`, `title` (max / min size, max width), `desktop`, `phone` (position, size, `fallback`, `crop_frac`), `shadow`, `float`, `pills`, `tag`, `timing` (`scroll_start`, `end_pause` ...).
- **`launch`:** `bg_dark`, `bg_sat`, `bg_push`, `vignette`, `title` (mono sizes, typing speed, prompt), `card` (tilt, `screen_fit`, fill), `shadow`, `caption`, `fade_out`.
- **Other:** `colors`, `fonts`, `contrast` (light / dark thresholds and the fixed accent for very dark colours), `sfx`, `sfx_db`, `lufs`.

## Limits
- Site mode uses screenshots only (no recordings inside the mockups).
- Without a mobile screenshot the phone shows the desktop page shrunk, not the real responsive layout.
- Scrolling is a smooth image pan: no cursor, clicks or hovers. Scroll moves snap to music beats only in the full render.
- The launch card is a 2.5D warp of a flat card; a screen recording on the card is supported but untested.
- Long titles and pills are shrunk, then cut with an ellipsis; long single words are hard-split, not hyphenated.
- Tested end to end on Windows with a drawn placeholder page (site) and two phone clips (launch), not a real website. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`colour must be a hex value like #2F5BEA`:** use six hex digits.
- **`cannot read desktop screenshot ...` / `cannot read b-roll clip ...`:** wrong path or unsupported file; use PNG / JPG / MP4 / MOV. Relative paths start from the plan's folder.
- **`launch mode needs at least one b-roll clip`:** add `clips`.
- **`warning: title needs N lines ... cut with an ellipsis`:** shorten the title.
- **Colours:** very dark colours (luminance < 0.15) switch the accent to the fixed mint from `contrast`; very light ones get dark text and dots.
- **Slow renders:** about 1.5-3.5 min of CPU time per 10 s (launch is slower: per-frame warp and shadow).

## Done checklist
- [ ] The title, pills, tag and address are true, and placeholder pages are labelled.
- [ ] The preview sheet was checked: no cut text, pills clear of the phone, the right section in view.
- [ ] The render is a new file (`_vN`), its length is right, and it measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music and sound effects are ones the user may publish.
