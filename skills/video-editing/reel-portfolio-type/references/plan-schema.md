# Plan schema - reel-portfolio-type

`python scripts/portfolio.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** (`image`, `images`, `music.path`) resolve against the plan file's folder first, then the skill folder. Absolute paths always work.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. The preview is `out/preview_sheet.jpg` (one still per scene, at 70% of it).
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `out` | file name | required | For example `portfolio_v1.mp4` |
| `music` | object | none | `{"path", "start": 0, "db": 0}`. Fades in 0.3 s and out 1 s |
| `scenes` | list | required | Played in order; each has `type` and `dur` (seconds) |

## Scenes

| Type | Keys (default) | What it shows |
|---|---|---|
| `count` | `to` (required), `from` 0, `label` "", `suffix` "" (e.g. `+`), `comma` true, `size` 460 | Big number counting up while a green fill rises inside the digits. Whole numbers only |
| `hello` | `lines` (required, list), `size` 120 | Lines typed in over the first 60% of the scene, green dot after the last letter |
| `swap` | `words` (required), `kicker` "I build", `size` 110, `images` (paths) or `cards` 3 | Small kicker + a big word that swaps through the list; screenshots or drawn dashboard cards fan in |
| `toggle` | `label` "Dark mode" | A switch flips and a circular wipe turns the background black. From 55% of this scene on, every later scene is dark |
| `tech` | `words` (required), `kicker` "built with", `size` 150 | Tool names revealed one after another with a letter scramble |
| `dots` | `to` (required), `steps` [4, 64, 1024], `label` "", `suffix` "" | Dot grid getting denser while a number counts in a 500x240 px box |
| `halftone` | `image` (required), `title` "", `subtitle` "", `cy` 0.4, `cell` 16 | The portrait as a dot halftone on black with a title and subtitle |

## Text limits
- Nothing wraps or auto-shrinks. At default sizes keep intro lines to about 12 characters, swap words to about 10, tool names to about 10, and the dot-grid number to about 5 digits.

## Audio
- A click on every cut, a whoosh into `toggle` and `halftone`, optional music. The mix is normalised to `lufs` (-14).
