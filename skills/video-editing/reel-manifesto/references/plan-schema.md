# Plan schema - reel-manifesto

`python scripts/manifesto.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder. Shot `src` paths are joined to `footage_dir` when it is set; an absolute `src` wins.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Top-level keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `items` | list | required | Text cards and shots, played in order |
| `out` | file name | required | For example `manifesto_v1.mp4` |
| `footage_dir` | path | none | Base folder for relative shot `src` paths |
| `music` | object | none (silent, warning) | `{"path", "start"}`. No `db`: the music is normalised with the mix to -14 LUFS |

## Every item

| Key | Type | Default | Meaning |
|---|---|---|---|
| `type` | `text` / `shot` | required | Black text card, or graded footage |
| `s` | float | required | Item length in seconds |
| `sfx` | `whoosh` / `suspense` | none | Sound effect at the item start |

## Text card

| Key | Type | Default | Meaning |
|---|---|---|---|
| `text` | string | required | The sentence; words fade in one by one |
| `emph` | list of words | `[]` | Words drawn in italic serif (case and a trailing `.` / `,` ignored) |
| `size` | int | 54 | Text size |
| `y` | float 0-1 | 0.5 | Vertical centre |

## Shot

| Key | Type | Default | Meaning |
|---|---|---|---|
| `src` | path | required | Clip file |
| `ss` | float | 0 | Start second in the clip |
| `speed` | float | 1.0 | Playback speed |
| `cx` | float 0-1 | 0.5 | Horizontal crop position |
| `push` | float | 0.05 | Zoom added over the shot |
| `hud` | bool | `true` | HUD brackets, label, timecode and rec dot |
| `label` | string | none | HUD label, upper-cased (`01 / LABEL`) |
| `text`, `emph`, `size`, `y` | | `y` 0.78 | Overlay sentence, as on a text card |
| `words` | list | none | Lyric mode: `[w, ...]` in equal slices of the shot, or `[[w, seconds], ...]`; `size` default 48, `y` 0.5 |
| `title`, `title_size`, `title_y` | | 170, 0.5 | Lyric mode: big italic serif title with a soft fade |

Shots dip to black at both ends (`dip_s`, 0.25 s); text cards do not. Lyric-mode words must be the user's own writing, never song lyrics.
