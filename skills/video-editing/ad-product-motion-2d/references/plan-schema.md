# Plan schema - ad-product-motion-2d

`python scripts/product.py PLAN.json [--preview] [--style other.json]`

## Paths and output
- **Plan paths** (`img`, `imgs`, `music.path`) resolve against the plan file's folder first, then the skill folder (so `assets/demo/hoodie_black.png` from `scripts/make_placeholders.py` works from anywhere). Absolute paths always work.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. Only the file name of `out` is used. The preview is `out/preview_sheet.jpg`.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `out` | file name | required | For example `product_v1.mp4` |
| `music` | object | style `audio.music` (none) | `{"path", "start": 0, "db": -14}`. A missing file is skipped with a message |
| `scenes` | list | required | Played in order. See below |

## A scene

| Key | Type | Default | Meaning |
|---|---|---|---|
| `dur` | seconds | required | Scene length |
| `bg` | colour key | required | Any key in `style.json` `colors` (`paper`, `dark`, `orange_bg`, ...) |
| `whip` | bool | false | Horizontal blur-slide in with a whoosh |
| `elements` | list | required | See below. Every scene also gets a slow 3.5% push |

## Elements
Every element has `type` and `t` (start second inside the scene, default 0). `x`, `y` are 0-1 fractions of the frame (centre of the element).

| Type | Keys | Notes |
|---|---|---|
| `words` | `tokens` `[[text, font, colour]]`, `y`, `size` (px), `stagger` 0.2 | Font `bold` / `script` / `logo` / `ui` / `ui_bold`; colour `ink` = auto black/white for the bg, or any colour key. One centred line, never wraps |
| `number` | `value`, `y`, `size`, `count` (s of count-up) | Orange-red gradient. With `count` the value is shown as a whole number |
| `product` | `img`, `x`, `y`, `scale` 1, `from` `left` / `right` / `bottom`, `rot` 0 | Slides in with a soft shadow, then floats gently |
| `carousel` | `imgs`, `labels` (same length), `y`, `scale`, `pick` (index), `click_t` 1.2 | A cursor travels to and clicks the picked card |
| `ui_card` | `title`, `chips` (list), `active` -1, `x`, `y`, `w` (fraction of width) | Drawn mock-up of an options card |
| `type_box` | `text`, `y`, `size`, `cps` 10 | Orange script typed with a caret and corner brackets |
| `swatches` | `title`, `colors` (colour keys), `pick`, `x`, `y`, `click_t` 1.0 | Colour picker with a click |
| `photo_fan` | `imgs` (3), `bgs` (3 colour keys), `y` | Three prints fanning out |
| `notify` | `title`, `sub`, `img`, `y` | Notification card sliding in from the right |
| `logo` | `text`, `tagline`, `size`, `y` | Left-to-right wipe, script tagline reveal, orange swoosh |

## Audio
- Automatic: **pop** on `number`, `product`, `notify`, `logo`; **click** on `carousel` / `swatches` clicks; **whoosh** on whip cuts. Music fades in 0.3 s and out 1 s. The mix is normalised to `audio.lufs` (-14).
