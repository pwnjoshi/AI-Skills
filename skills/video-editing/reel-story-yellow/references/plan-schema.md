# Plan schema - reel-story-yellow

`python scripts/story.py PLAN.json [--preview] [--style other.json] [--retranscribe]`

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
| `out` | file name | required | For example `story_v1.mp4` |
| `keywords` | list of words | `[]` | Spoken words shown in the yellow handwritten glow (side captions and curved text). 3-7 works best |
| `face` | object | style `face` (`0.5, 0.46, 0.31`) | Face centre and height as fractions. Centres zooms, zoom blur, speed lines, curved text and the dim spotlight |
| `music` | object | none | `{"path", "start": 0, "db": -24}` |
| `beats` | list | required | See below |

## A beat
Each beat runs from its `from` word to the next beat. Beat 1 always starts at 0 s.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `from` | word | required | Spoken word, matched in order (case and punctuation ignored) |
| `wi` | int | none | Transcript index to start searching from |
| `zoom` | `[a, b]` | `[1.0, 1.06]` | Zoom from a to b over the beat |
| `grade` | `color` / `dim` | `color` | `dim` darkens everything but a spotlight on the face |
| `layout` | `"panel"` | none | Shows the frame as a tilted comic panel on yellow halftone |
| `captions` | bool | true | Side captions on or off for this beat (turn off under curved text) |
| `elements` | list | `[]` | See below |

## Elements
Every element may have `at` (a spoken word at or after the beat word; it appears then) or `delay` (seconds after the beat start, default 0.04).

| Type | Keys | Notes |
|---|---|---|
| `bubble` | `text` (`"TWO|LINES"`), `x`, `y` (required, 0-1), `rot`, `tail` (`down-left` / `down-right`) | Yellow comic bubble, pops and wobbles |
| `chapter` | `kicker` (`"Next,"`), `label` (`"The Conflict"`) | Yellow handwritten kicker over a dark pill, slides in from the left |
| `curve_text` | `text`, `start_deg` (155), `span_deg` (-130) | Letters typed along an arc under the face. About 20 characters fit |
| `speed_lines` | none | White streaks at the frame edges |
| `zoom_blur` | none | Radial zoom-blur transition with a whoosh |

## Transcript
- **Engine:** faster-whisper. The model comes from `$WHISPER_MODEL` and defaults to `small.en`.
- **Cache:** `out/words.json`, keyed by the voice file's path, size and time. `--retranscribe` forces a new one.

## Audio
- **Voice** at full level, **music** under it at `db`, a **whoosh** on each zoom blur and a **pop** on each bubble and chapter. The mix is normalised to `audio.lufs` (-14).
