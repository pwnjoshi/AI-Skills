# Plan schema - reel-device-showcase

`python scripts/showcase.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Common keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `mode` | `"site"` / `"launch"` | `"site"` | Desktop + phone mockups, or typed title + tilted card over b-roll |
| `seconds` | float | 12 | Render length |
| `color` | hex string | `#2F5BEA` | Site: background colour. Launch: accent colour |
| `title` | string | `""` | Site: bold title, 2 lines max. Launch: typed in monospace |
| `address` | string | `""` | Address-bar text (launch: the card's title bar) |
| `pills` | list of strings | `[]` | First 3 used. Launch uses only the first, as the caption pill |
| `music` | object | none | `{"path", "start": 0, "db": 0}` |
| `out` | file name | required | For example `device_site_v1.mp4` |
| `style` | file name | `style.json` | Another style file in the skill folder |

## Site mode

| Key | Type | Default | Meaning |
|---|---|---|---|
| `desktop` | path | required | Desktop full-page screenshot (PNG / JPG) |
| `mobile` | path | none | Mobile full-page screenshot |
| `mobile_fallback` | `"fit"` / `"left"` / `"crop"` | `"fit"` | What the phone shows without a mobile screenshot |
| `tag` | string | none | Small site-name tag under the pills |
| `scroll_moves` | int | 3 | Number of eased scroll moves. They snap to a close music beat in the full render |

## Launch mode

| Key | Type | Default | Meaning |
|---|---|---|---|
| `screen` | path | required | Image or video shown on the tilted card |
| `screen_fit` | `"fit"` / `"cover"` | `"fit"` | Fit keeps the aspect (letterboxed on a dark fill) |
| `clips` | list | required | `{"src", "ss"}` b-roll clips. The length is split evenly; short clips loop and a start past the end is pulled back, both with a warning |
