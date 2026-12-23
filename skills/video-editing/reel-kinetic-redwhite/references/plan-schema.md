# Plan schema - reel-kinetic-redwhite

`python scripts/kinetic.py PLAN.json [--preview] [--style other.json] [--retranscribe]`

## Paths and output
- **Plan paths** (`video`, `audio`, `music.path`) resolve against the plan file's folder first, then the skill folder. Absolute paths always work.
- **Style paths** (SFX in `style.json`) resolve against the style file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. Only the file name of `out` is used.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `video` | path | required | Cut 9:16 talking-head video |
| `audio` | path | the video | Voice track. The reel is as long as this file |
| `out` | file name | required | For example `kinetic_v1.mp4` |
| `face` | object | style `face` (`0.5, 0.46, 0.31`) | `{"cx", "cy", "h"}`: face centre and height as fractions of the frame. Drives zoom centres and panel crops |
| `music` | object | none | `{"path", "start": 0, "db": -24}` |
| `beats` | list | required | See below |

## A beat
Each beat runs from its `from` word to the next beat. Beat 1 always starts at 0 s.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `from` | word | required | Spoken word, matched in order (case and punctuation ignored) |
| `wi` | int | none | Transcript index to start searching from (for a word said several times) |
| `layout` | `full` / `panels3` / `grid2x2` | `full` | Full frame, 3 horizontal face strips, or a 2x2 face grid on red |
| `treatment` | `color` / `mono` / `redpop` / `duotone` | required | Colour grade of the frame (or the default for panels) |
| `panel_treatments` | list | auto | Per-panel treatments. `panels3` uses up to 3, `grid2x2` needs 4 |
| `zoom` | `[start, end]` | style `zoom.default` `[1.0, 1.06]` | Full layout only. start > end = punch-in that settles; start < end = slow push |
| `flash` | bool | false | White flash on the cut |
| `kinetic` | object | none | `{"text": "TWO|LINES", "style": "red_slab", "rot": -6, "y": 0.2}` |

## Kinetic text
- **`text`:** uppercase is best. `|` starts a new line. Lines pop in with a small stagger.
- **`style`:** `red_slab` (white on red), `white_slab` (red on white), `black_slab` (red on black), `outline` (white with red outline and drop shadow).
- **`rot`:** resting tilt in degrees. **`y`:** vertical centre of the block, 0-1.

## Transcript
- **Engine:** faster-whisper. The model comes from `$WHISPER_MODEL` and defaults to `small.en`.
- **Cache:** `out/words.json`, keyed by the voice file's path, size and time. `--retranscribe` forces a new one.

## Audio
- **Voice** at full level, **music** under it at `db`, a **whoosh** when the layout changes and a **pop** on each kinetic beat. The mix is normalised to `audio.lufs` (-14).
