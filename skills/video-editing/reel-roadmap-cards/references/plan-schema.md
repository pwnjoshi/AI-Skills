# Plan schema - reel-roadmap-cards

`python scripts/roadmap.py PLAN.json [--preview] [--style style_x.json]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder. With `footage_dir`, clip `src` values are joined to it.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. The preview writes `out/preview_sheet.jpg`.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `out` | file name | required | For example `roadmap_v1.mp4` |
| `music` | object | required | `{"path", "start": 0}` |
| `steps` | list | required | 1-9 `{"title", "sub": optional, "image": optional}` |
| `clips` | list | required | 2+ `{"src", "ss": 0, "cx": 0.5}`; `cx` = horizontal crop 0-1 |
| `footage_dir` | path | `""` | Folder for relative clip names |
| `header` | string | none | Header pill on top; empty = no pill |
| `cta` | string | none | CTA pill at the end; without it the outro is cut to 3 beats |
| `intro_beats` | int | 3 | Beats before the first card |
| `beats_per_step` | int | 6 | Beats each card stays |
| `outro_beats` | int | 7 | Beats after the last card |
| `beats_per_clip` | int | 3 | Beats per background cut |
| `style` | file name | `style.json` | Another style file. `--style` wins |

## Text
- `->` in a `sub` line becomes an accent arrow ("Idea -> working demo").
- Titles shrink from 70 px to 44 px, then wrap to 3 lines; sub lines wrap to 3 lines; beyond that the text ends with "..." and a warning.
- `image`: a PNG with transparency is shown whole; photos and screenshots are fitted into a rounded thumbnail. It is dropped with a warning if the text leaves no room.

## Footage
- Beats come from librosa. A repeated clip starts later to show a new moment, wrapped inside its real length; failed reads retry from the clip's end, then from 0.
