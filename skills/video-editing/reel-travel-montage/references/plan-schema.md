# Plan schema - reel-travel-montage

`python scripts/travel.py PLAN.json [--preview] [--style style_x.json]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder. With `footage_dir`, scene `src` values are joined to it.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. Write `"out": "travel_v2.mp4"`, not `"out/travel_v2.mp4"`.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.
- **Style file:** `--style` wins, then the plan's `style`, then `style.json` (plan folder first, then skill folder).

## Top-level keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `footage_dir` | path | `""` | Folder for relative `src` names |
| `music` | object | required | `{"path", "start"}` |
| `max_seconds` | number | required | Hard length cap; the end is clipped to it |
| `lead_beats` | int | 0 | Shifts all cuts by N beats |
| `out` | file name | required | For example `travel_v1.mp4` |
| `style` | file name | `style.json` | `style_night.json` for the night preset |
| `transition` | string | `flash` | Default cut: `flash`, `tiles`, `strips`, `slice` |
| `transition_sfx` | string | `auto` | `auto` (tiles = click, others = whoosh), `click`, `whoosh`, `pop`, `none` |
| `scenes` | list | required | See below |

## Every scene
- `type` (required), `beats` (length in music beats, required).
- `sfx`: `whoosh`, `pop` or `click` on the cut (a key of the style's `sfx`). It replaces the transition sound.
- `flash` (default true): the white flash on this cut. `transition`, `transition_sfx`: per-scene override. The first scene never has a transition.

## Scene types

| Type | Keys | Notes |
|---|---|---|
| `mask_title` | `text`, `src`, `ss`, `size` 470, `hold` 0.55, `bg` | The word is a window into the clip, then opens to full frame. `size` auto-shrinks to fit; `hold` = share of the scene before it opens; `bg: "paper"` = cream, else black |
| `clip` | `src`, `ss` 0, `speed` 1.0, `cx` 0.5, `push` 0.06, `title` | `speed` 0.5 = slow motion; `cx` = horizontal crop centre; `push` = slow zoom |
| `end_title` | like `clip` | Darkens 45% under the title |
| `split3` | `clips`: 3 x `{src, ss, speed, cx}` | Three strips slide in from alternate sides |
| `card` | `bg` (`dark` or any colour key), `title` | Plain colour background |

## A title
```json
{"text": "CITY NAME", "font": "serif", "size": 130, "color": "gold", "y": 0.36, "track": 0.12,
 "scrim": 0.4, "kicker": "THE YEAR IN FRAMES", "kicker_font": "sans", "kicker_size": 40, "kicker_color": "white", "kicker_pos": "below"}
```
- `font`: `serif`, `serif_italic`, `heavy`, `sans`. `color`: `gold`, `white`, `paper`, `dark`.
- `size` shrinks until the title fits 90% of the width. `track` = letter spacing. `y` = centre as a fraction of the height.
- `scrim` (0-1): soft dark band behind the title. `kicker`: small second line, above by default, `"kicker_pos": "below"` puts it under.

## Timing
- Beats are detected (librosa) from `music.start`; scene boundaries snap to the beat grid. The printed `cuts` list shows each cut in seconds.
- Transitions last 0.3 s. The last scene always fades to black over 12 frames.
