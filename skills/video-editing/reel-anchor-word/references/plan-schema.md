# Plan schema - reel-anchor-word

`python scripts/anchor.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder. With `footage_dir`, clip `src` values are joined to it.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. The preview writes `out/preview_sheet.jpg`.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Top-level keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `word` | string | required | The anchor word, one word |
| `music` | object | required | `{"path", "start"}` |
| `max_seconds` | number | required | Hard length cap |
| `out` | file name | required | For example `anchor_v1.mp4` |
| `footage_dir` | path | `""` | Folder for relative clip names |
| `segments` | list | required | Played in order, see below |
| `end_card` | object | required | `{"above": [lines], "below": [lines], "beats": 8, "handle": optional}` |

## A segment

| Key | Type | Default | Meaning |
|---|---|---|---|
| `beats` | int | required | Length in detected music beats |
| `src`, `ss` | path, seconds | -, 0 | The clip and its start (not needed for `wall` / `ring`) |
| `speed`, `cx` | number | 1.0, 0.5 | Playback speed; horizontal crop centre 0-1 |
| `treat` | string | `color` | `color`, `mono`, `orange`, `green`, `pink`, `redmono` |
| `fx` | string | none | `giant` (huge cropped word at the top), `echo` (offset tinted copies), `grid` (needs `clips`: 1-4 `{src, ss}` over 16 tiles), `wall` (scrolling repeated word, no clip), `ring` (rotating word rings, no clip) |
| `select` | bool | false | Selection box with handles around the word |
| `sfx` | string | none | `whoosh`, `pop` or `click` at the cut |

## End card
- The word sits in the same spot as during the reel, in orange. `above` lines stack above it, `below` lines under it, each fading in with a short stagger.
- `handle` is a small mono line below the card text. Use it only for a handle or URL the user gives.

## Timing
- Beats are detected (librosa) from `music.start`. Each cut lands on a beat; the end is clipped to `max_seconds`.
