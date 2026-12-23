# Plan schema - reel-scrapbook-vlog

`python scripts/scrapbook.py PLAN.json [--preview] [--style style_x.json]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder. With `footage_dir`, clip and sticker `src` values are joined to it.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. The preview writes `out/preview_sheet.jpg`.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `out` | file name | required | For example `scrapbook_v1.mp4` |
| `footage_dir` | path | `""` | Folder for relative clip and sticker names |
| `style` | file name | `style.json` | Another style file. `--style` wins |
| `seconds` | number | 60 | Maximum length |
| `frame` | string | `paper` | `paper` (16:9 photo window on paper) or `full` (full screen) |
| `window_aspect` | number | 1.7778 | Paper window aspect (paper only) |
| `clips` | list | required | `{"src", "ss", "cx", "cy", "caption"}`; `cx` / `cy` = crop centre 0-1 (0 = left / top) |
| `timing` | string | `beats` with music | `beats` or `seconds` (forced without music) |
| `beats_per_clip` | int | 4 | Beats per clip in beats mode |
| `seconds_per_clip` | number | 2.0 | Seconds per clip in seconds mode (min 0.4) |
| `music` | object | none | `{"path", "start", "db": 0}` |
| `clip_audio` | bool | false | Mix each clip's own sound under the music at `clip_db` (default -16) |
| `stickers` | list | `[]` | See below |
| `title` | string | none | Handwritten title on top |
| `stamp` | object | none | `{"place", "date", "style", "x", "y", "t"}` |

## A sticker
```json
{"src": "stills/photo_01.jpg", "t": 1.0, "dur": 3.0, "x": 0.2, "y": 0.25, "size": 390, "rot": -7, "tape": true}
```
- `t` (default 0.5 + 1.5 x index) = second it pops in; `dur` (default: to the end).
- `x`, `y` = centre as fractions of the frame; `size` = longest side in px; `rot` = degrees. Without `x` / `y` / `rot`, stickers use the 4 style slots in turn.
- Transparent PNGs get a white border that follows their outline.

## The stamp
- `style`: `rubber` (red rubber stamp, default on paper) or `film` (orange film-camera date, default on full).
- `place` and `date` are drawn in caps; leave `date` blank when it is not known. `t` (default 0.6 s) = when it appears.
