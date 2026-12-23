# Plan schema - reel-examples-breakdown

`python scripts/talk_cards.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `look` | string | `"examples"` | Must be `"examples"` for this skill |
| `title` | string | none | Fixed title on top. `*word*` is drawn yellow. Balanced 2-line wrap, shrinks to fit |
| `intro` | object | none | `{"video", "voice", "seconds"}`: a talking-head intro shown full frame with captions, then shrunk into the window. `voice` defaults to the video's audio, `seconds` to 3.0 (capped at the video length) |
| `accent` | list of words | `[]` | Intro caption words shown in yellow. With no list, a number, else the longest non-filler word per phrase is picked |
| `examples` | list | required | 1-9 examples, see below |
| `seconds_per` | float | 3.0 | Default seconds per example (min 1.2) |
| `snap` | bool | `true` | Move each cut between examples to the nearest music beat (within 0.35 s) |
| `music` | object | none | `{"path", "start"}`. Level comes from `style.json` (`music_db` -8, ducked to `music_under_db` -22 under the intro) |
| `clip_db` | number | `null` | Mix each clip's own sound at this level; `null` = clip sound off |
| `style` | path | `style.json` | Another style file |
| `out` | file name | required | For example `examples_v1.mp4` |

## An example
```json
{"src": "clips/clip_1.mp4", "ss": 1.0, "label": "Night flight", "stat": "", "seconds": 3.0}
```
| Key | Meaning |
|---|---|
| `src` | The clip (cover-cropped to the 940x1100 window) |
| `ss` | Start second inside the clip |
| `label` | Short label in the numbered yellow pill (ends in `...` if too long; empty = number only) |
| `stat` | Optional small dark pill at the window bottom. Only text the user typed; leave empty otherwise |
| `seconds` | Optional length for this example (default `seconds_per`) |

## Timeline
- Intro (if any) from 0 to `intro.seconds`; the last 0.4 s shrink the frame into the window.
- Then each example in order. Each cut gets an entry zoom, a short white flash, a whoosh, and the pill (circle pops, then the label slides open, with a click).
- Progress dots under the window fill up as the examples go by.

## Transcript (intro only)
- **Engine:** faster-whisper. The model comes from `$WHISPER_MODEL` and defaults to `small.en`.
- **Cache:** the transcript is kept in `out/words.json`, keyed by the voice file's path, size and time, so it is reused until the voice changes.
