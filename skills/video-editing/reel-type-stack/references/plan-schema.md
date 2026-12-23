# Plan schema - reel-type-stack

`python scripts/type_stack.py PLAN.json [--preview] [--style style_x.json]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder. With `footage_dir`, clip `src` values are joined to it.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. The preview writes `out/preview_sheet.jpg`.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `out` | file name | required | For example `type_stack_v1.mp4` |
| `music` | object | required | `{"path", "start", "db": 0}`. `path` and `start` are required |
| `clips` | list | required | `{"src", "ss": 0, "cx": 0.5}`. Videos or stills (png / jpg / webp). `cx` = horizontal crop centre 0-1 |
| `footage_dir` | path | `""` | Folder for relative clip names |
| `lines` | list of strings | required | Line markup, see below |
| `end` | string | none | Final line shown alone after an automatic wipe (same markup) |
| `timing` | object | style `timing` | Merged over the style: `lead_beats` 2, `beats_per_line` 2, `clip_beats` 4, `repeat_beats` 1, `repeat_hold_beats` 2, `end_beats` 5 |
| `sfx` | bool | `true` | Click / whoosh / roll / end sound effects |
| `style` | file name | `style.json` | Another style file (plan folder first, then skill folder). `--style` on the command line wins |

## Line markup

| Markup | Result |
|---|---|
| `#text` | big serif |
| `_text` | small italic serif |
| `text` | medium sans caps, letter-spaced |
| `*word*` | gold accent, inside any line |
| `---` | wipe the stack (up and out) and start a new one |
| `@2026>2027` | big odometer year; changing digits roll one slot later, up only, same digit count |
| `%5 text` | repeat wall: the line 5 times, one per `repeat_beats`, older copies dim. `text` may carry `#` or `_` |

## Timing
- **Beats** are detected (librosa) in the first 40 s of the song from `start`; later slots continue on the median beat grid.
- **Each line** lands on its beat slot; the block re-centres smoothly as lines are added.
- **Clips** change every `clip_beats`. A clip used again continues and wraps back before its end.
