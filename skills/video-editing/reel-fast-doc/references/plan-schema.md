# Plan schema - reel-fast-doc

`python scripts/fastdoc.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** (`src`, `music.path`, per-card `sfx`) resolve against the plan file's folder first, then the skill folder. A missing file stops the render with `file not found`.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `out` | file name | required | For example `fastdoc_v1.mp4` |
| `cards` | list | required | Card objects or card lines (see below) |
| `theme` | `dark` / `light` | `dark` | Word and number cards only |
| `music` | object | none | `{"path", "start": 0, "db": 0}`. Without music, timing falls back to seconds |
| `timing` | `beats` / `seconds` | `beats` | Cut on music beats, or on per-card seconds |
| `beats_per_card` | int | 2 | Default card length in beats |
| `seconds_per_card` | float | 1.2 | Default card length in seconds timing |
| `style` | file name | `style.json` | Another style file in the skill folder |

## Cards

| Type | Keys | Card line |
|---|---|---|
| `word` | `text` - a `[bracketed]` word or `[several words]` gets the yellow wipe box | `w: this is a [fast] doc` |
| `number` | `value`, `label` (wraps to 3 lines, then shrinks to 44 px, then is cut with "...") | `n: 62 \| clips in one folder` |
| `image` | `src`, `caption` - black and white, grain, glitch entry, slow push | `i: photos/a.jpg \| caption` |
| `article` | `src`, `caption`, `hl_y` (marker height 0-1 of the visible card, default 0.5) | `a: shots/page.png \| caption \| 0.3` |
| `title` | `text` - chrome title, upper-cased | `t: TITLE` |

Per card, all types:

| Key | Default | Meaning |
|---|---|---|
| `beats` | `beats_per_card` | Length in beats |
| `s` | `seconds_per_card` | Length in seconds (seconds timing) |
| `sfx` | style default per type | Path to a sound; `""` = silent |
| `cut` | alternates `glitch` / `flash` | Cut effect into this card (image cards get none) |

## Timing
- **Beats:** the song is analysed with librosa and shifted so a beat lands on 0 s; each cut lands on a beat. Titles and article cards read better with 3-4 beats.
- **Length:** cards x beats. At ~120 BPM and 2 beats per card, 9 cards is about 10-14 s.

## Audio
- Default SFX per card type (`style.json` `sfx`): click on words, flash on numbers, whoosh on images and articles, a shimmer on titles. Music at `db`, mix normalised to `lufs` (-14).
