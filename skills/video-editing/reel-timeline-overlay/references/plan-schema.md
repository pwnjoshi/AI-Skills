# Plan schema - reel-timeline-overlay

`python scripts/timeline.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `out` | file name | required | For example `timeline_v1.mp4` |
| `seconds` | float | required | Render length |
| `clips` | list | required | `{"src", "ss": 0, "dur"?, "cx": 0.5, "label"?}`. No `dur` = share the rest evenly; the last clip runs to the end. `label` replaces the file name on the V1 block |
| `layers` | list or `"auto"` | `[]` | See below |
| `music` | object | none | `{"path", "start": 0, "db": -13, "label"?}`. `label` replaces the file name on the A1 block |
| `sfx_dir` | path | `assets/sfx` in the skill | Folder the layer names are matched against |
| `theme` | string | `"teal"` | `teal`, `graphite` or `green` |
| `sequence` | string | `"Sequence 01"` | Panel title (shortened with "..." if needed) |
| `stack` | string | `"cascade"` | `cascade` = each block one row lower (stacked look); `pack` = first free row |
| `preview_scale` | int | 4 | Preview sheet downscale |
| `style` | file name | `style.json` | Another style file in the skill folder |

## A layer
```json
{"t": 1.4, "label": "pop", "sfx": "pop", "db": -3, "dur": 0.5}
```
- **`t`:** seconds, or `"auto"` = the next music beat at least `auto_gap_s` (1.6 s) after the previous layer. Layers at or after `seconds - 0.25` are dropped.
- **`sfx`:** a sound-effect name, matched loosely (`woosh` finds `whoosh.wav`), or an absolute path. Without `sfx` the layer is a silent dashed marker (1 s).
- **`label`:** the block text. Without it the file name is shown, through `display_names` in `style.json`.
- **`db` / `dur`:** optional level and block length (default: the file length).
- **`"layers": "auto"`** cycles the short SFX files (2.3 s or less) on the beat grid.
