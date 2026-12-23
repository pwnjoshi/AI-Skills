---
name: ad-product-motion-2d
description: Build a 2D product spec-ad (9:16, no footage) from transparent product PNG cutouts - word-by-word headlines (bold + orange script accents), gradient number slam with count-up, products sliding in with soft shadows, a product carousel with cursor click, mock UI card and colour swatches, typed text box, fanned photo prints, "New order" notification cards, logo wipe with script tagline and swoosh, whip transitions, pop / click / whoosh SFX + music at -14 LUFS. Needs 1-4 transparent PNG cutouts, a brand name and a headline; music optional. Use when someone wants a merch or clothing drop, a small-shop product launch, a print-on-demand promo or a product feature teaser. 2D only.
---

# Product motion spec-ad (2D)

Paper-white and dark cards with bold black type, orange script accents, product cutouts that slide in with shadows, and quick whip cuts.
See `examples/preview.jpg` for the look and `references/look-notes.md` for what makes it work. If `references/local/` exists (reference stills kept on this machine only, never in the repo), look at those too before planning.

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.

## When to use / when not
- **Use for:** a product launch or drop where the user has clean cutout images of the product.
- **Not for a real app or website demo:** use reel-screen-callouts (screen recording) or reel-device-showcase (site in a device mockup).
- **Not for a fact rundown from photos:** use reel-fast-doc.
- **Not for 3D:** no turntables, no fabric simulation.

## Inputs
- **Required:**
  - 1-4 product images as **transparent PNG cutouts** (RGBA), roughly square, 500-1000 px wide. A JPG or a PNG with a background shows as a box; this skill does not remove backgrounds.
  - A brand name and an opening headline.
- **Optional:** option names, a tagline, a second line, one real number, a music bed the user is allowed to use.
- **Test assets:** `python scripts/make_placeholders.py` draws placeholder hoodies into `assets/demo/`.

## 0. Setup (once)
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- **macOS / Linux:** `bash scripts/setup.sh`

Setup installs the Python packages, writes simple synthesised sound effects to `assets/sfx/`, and runs `scripts/check_env.py`. Continue only when it prints `READY`.
- **Fonts:** Segoe UI Black / Semibold, Segoe Script and Bahnschrift by default; missing fonts fall back (Caveat or Pacifico for the script, Arial, DejaVu Sans) with a warning. Put your own `.ttf` in `assets/fonts/` or set `FONT_DIR`.
- No transcription and no model download: this skill has no voice.

## 1. Write the plan
1. Copy `examples/plan_demo.json` to a work folder, for example `WORK/plan.json`.
2. Point `img` / `imgs` at your cutouts (absolute, or relative to the plan file) and set `music` or remove it.
3. Replace every word, number and notification with things that are true for the product. Keep the structure: headline -> number or product entrance -> options -> customisation -> proof -> logo. About 10-15 s.
4. Drop scenes that need material you do not have (the photo fan needs 3 products; order cards need real orders).

All plan keys are in `references/plan-schema.md`.

## 2. Preview, then look
```
python scripts/product.py WORK/plan.json --preview      # WORK/out/preview_sheet.jpg (one still per scene)
```
Open the image and check that:
- Nothing runs off the sides (headlines never wrap).
- Products do not cover text.
- Each image has the right name in the carousel and notifications.

If something is wrong, fix sizes, `y` or `t` and preview again.

## 3. Render and verify
```
python scripts/product.py WORK/plan.json                # WORK/out/<out>; an existing name becomes _v2, _v3 ...
python scripts/check.py WORK/out/<name>.mp4 8           # frame sheet + length + loudness
```
- **Loudness:** must be -14 LUFS ±1.
- **Length:** the sum of the scene durations.
- **Frames:** look at the frame sheet before calling it done.

## Rules
- **On-screen text is only true text** for the product and the user. Never invent prices, stats, reviews, order counts, customer names or follower and view counts.
- **"New order" cards only** if the user really gets orders for those items.
- **Do not name people** in product photos unless the user did.
- **Never overwrite a render.** The renderer auto-versions an existing name to the next free `_vN`.
- **Music and SFX:** use only music the user owns or has a licence for. The bundled SFX are synthesised and free to use.
- **References are for analysis only.** Never copy another brand's footage, music, art, logo or copy.

## Style knobs (`style.json`)
- **`size`** [1080, 1920] (other sizes untested), **`fps`** 30.
- **`colors`:** `paper`, `ink`, `accent` (orange), `accent2` (red), `dark`, `card`, `mute`, `orange_bg`. Any of them can be a scene `bg`.
- **`fonts`:** `bold`, `script`, `logo`, `ui`, `ui_bold` (first font found wins).
- **`motion`:** `word_in_s` 0.18, `word_rise_px` 40, `product_in_s` 0.5, `float_px` 10, `scene_push` 0.035, `whip_s` 0.12.
- **`shadow`:** `blur` 26, `offset` [0, 30], `alpha` 90.
- **`audio`:** `lufs` -14, default `music` (none) + `music_start` + `music_db`, `whoosh_db` -22, `pop_db` -24, `click_db` -24.

## Limits
- 2D only: no 3D product renders, macro detail shots, fabric simulation or depth of field.
- Needs transparent PNG cutouts; there is no background removal.
- UI cards and swatches are drawn mock-ups, not a real app. The tagline "write-on" is a reveal, not true stroke animation.
- Tested end to end on Windows with one 15 s demo using drawn placeholder products. Real product photos are untested. macOS and Linux should work through the font fallbacks, but have not been tested.

## Troubleshooting
- **`KeyError: 'size'` / `'y'` / `'scale'`:** a required element key is missing (see `references/plan-schema.md`). A `KeyError` on a colour name: it is not in `style.json` `colors`.
- **Headline cut off at the sides:** lower `size`, or split it into two `words` elements with different `y`.
- **`music not found, skipped`:** fix `music.path`. Without music the SFX alone are normalised to -14 LUFS and sound loud.
- **Carousel shows fewer cards than images:** `labels` is shorter than `imgs`.
- **`font 'script': none of [...] found`:** install a script font (for example Caveat) or drop a `.ttf` into `assets/fonts/`.

## Done checklist
- [ ] Every headline, number and notification is true for the user's product.
- [ ] The preview sheet was checked: nothing cut off, products not over text, right names on the right images.
- [ ] The render is a new file (`_vN`) and measures -14 LUFS ±1.
- [ ] The frame sheet from `scripts/check.py` was looked at.
- [ ] The music, sound effects and product images are ones the user may publish.
