# Plan schema - reel-property-tour

`python scripts/travel.py PLAN.json [--preview] [--style style_x.json]`

This skill uses the travel-montage renderer with its own calm `style.json` (no flash, light grade, orange labels).

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder. With `footage_dir`, scene `src` values are joined to it.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Top-level keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `footage_dir` | path | `""` | Folder for relative `src` names |
| `music` | object | required | `{"path", "start"}` |
| `max_seconds` | number | required | Hard length cap; set it a little above total beats x beat length |
| `lead_beats` | int | 0 | Shifts all cuts by N beats |
| `out` | file name | required | For example `property_v1.mp4` |
| `style` | file name | `style.json` | Another style file |
| `scenes` | list | required | `clip` per shot, optional `card` at the end |

## Scenes

| Type | Keys | Notes |
|---|---|---|
| `clip` | `src`, `ss` 0, `beats`, `push` (0.08 here), `flash` (set false), `cx` 0.5, `speed` 1.0, `sfx`, `title` | `cx` = horizontal crop centre; `sfx`: `whoosh` / `pop` / `click` on the cut |
| `card` | `bg` (`dark` or any colour key), `beats`, `flash`, `title` | Plain end card |

Also available from the shared renderer: `mask_title`, `end_title`, `split3` (see reel-travel-montage). The last scene always fades to black.

## A label (`title`)
```json
{"text": "LIVING ROOM", "font": "bold", "size": 150, "color": "orange", "track": 0.02, "y": 0.42, "scrim": 0.45,
 "kicker": "south-facing", "kicker_font": "serif_italic", "kicker_size": 64, "kicker_color": "white", "kicker_pos": "below"}
```
- `font`: `bold`, `serif`, `serif_italic`, `heavy`, `sans`. `color`: `orange`, `white`, `gold`, `ink`, `paper`, `dark`.
- `size` shrinks until the label fits 90% of the width; the `kicker` line does not shrink.
- `scrim` (0-1): soft dark band behind the label. `y` = centre as a fraction of the height.
