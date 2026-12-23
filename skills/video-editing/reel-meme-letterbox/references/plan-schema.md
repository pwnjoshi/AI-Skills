# Plan schema - reel-meme-letterbox

`python scripts/letterbox.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder. Clip `src` paths are joined to `footage_dir` when it is set; an absolute `src` wins.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `out` | file name | required | For example `letterbox_v1.mp4` |
| `seconds` | float | rest of the clip after `ss` | Render length, at most 60 s |
| `footage_dir` | path | none | Base folder for relative clip `src` paths |
| `style` | file name | `style.json` | Alternative style file in the skill folder |
| `variant` | `meme` / `comment` | `meme` | Meme text above the band, or a comment card above it |
| `layout` | `letterbox` / `full` | `letterbox` | Band on black, or the clip fills the frame (not with `comment`) |
| `band_aspect` | `"16:9"`, `"4:3"`, `"1:1"`, `"4:5"` or a number | `band.aspect` (16:9) | Band shape, 1:2 to 3:1. Tall bands are capped at 56% of the frame height |
| `band_y` | float 0-1 | 0.53 | Band centre height |
| `clip` | object | required | `{"src", "ss", "cx", "cy"}`: crop position 0-1 (default 0.5) |
| `top`, `bottom` | string | none | Meme text. Top 112 px shrinking to 58, up to 3 lines; bottom up to 2 lines. Too long -> ellipsis and a warning |
| `comment` | object | required for `comment` | `{"name", "text"}`; text 60 -> 40 px, up to 4 lines. `name` defaults to `sample` |
| `phase2` | object | none | Second phase, see below |
| `captions` | list | none | `[{"t0", "t1", "text"}]`, timed by hand |
| `caption_style` | `yellow_serif` / `white_bold` | `yellow_serif` | Caption look |
| `clip_audio` | bool | `true` | Keep the clip's own sound |
| `clip_db` | float | 0 | Clip sound level |
| `music` | object | none | `{"path", "start", "db"}`; `db` defaults to -18 |

## Phase 2
```json
{"at": 5.0, "mode": "swap", "src": "arrival_sign.mov", "ss": 8.5, "cx": 0.5, "cy": 0.05, "top": "and then: ...", "sfx": "whoosh"}
```
- **`at`:** start second, between 0.3 s and the end minus 0.3 s.
- **`mode`:** `swap` (default; hard cut to `src` from `ss`, crop `cx` / `cy`) or `punch` (zoom into the same clip: `zoom` default 1.45, point `fx` / `fy` as 0-1 of the band).
- **`top` / `bottom`:** replace the text from this point; omit to keep it.
- **`sfx`:** `whoosh`, `pop`, `click` or `flash` at the switch (`woosh` is accepted too).
