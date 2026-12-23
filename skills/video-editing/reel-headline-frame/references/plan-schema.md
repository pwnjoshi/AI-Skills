# Plan schema - reel-headline-frame

`python scripts/looks.py PLAN.json [--preview] [--style FILE]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.
- **Style:** `style.json` in the skill folder, or the file given with `--style`.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `look` | string | `"headline"` | Must be `"headline"` for this skill |
| `video` | path | required | Cut talking-head video (cover-cropped to 1080x1920) |
| `voice` | path | required | Voice audio (may be the same file as `video`) |
| `out` | file name | required | For example `headline_v1.mp4` |
| `seconds` | float | voice length | Render length. Video past its end holds the last frame |
| `face` | object | `{"cx": 0.5, "cy": 0.42, "h": 0.3}` | Face centre and height as fractions of the frame. Sets the window crop and the bubble crop |
| `title` | string | none | Fixed title. `*word*` (or `*two words*`) is drawn yellow. 2 lines max, shrinks to fit |
| `kicker` | string | none | Small grey line above the title |
| `accent` | list of words | `[]` | Caption words shown in yellow. In a phrase without one, a number, else the longest non-filler word is picked |
| `screen` | path | none | One screenshot (png / jpg / webp) or screen recording used by every `screen` event |
| `events` | list | `[]` | See below |
| `music` | object | none | `{"path", "start", "db"}`. All three are required, for example `"db": -22` |

## An event
```json
{"type": "pill", "at": "grant", "nth": 1, "text": "All Builders Welcome Grant"}
{"type": "screen", "at": "twice", "dur": 2.4}
```
| Key | Meaning |
|---|---|
| `type` | `pill` (numbered checklist pill, stays to the end) or `screen` (cut-away inside the window) |
| `at` / `nth` | The spoken word it starts on, and which time it is said (1 = first). Case and punctuation are ignored |
| `offset` | Optional shift in seconds |
| `text` | Pill label |
| `dur` | Cut-away length in seconds (default `dur.screen`, 3.0) |

## Behaviour
- **Pills** are numbered in spoken order and stack top-down in a block that ends just above the window's bottom edge. Older pills dim slightly when a new one lands.
- **Cut-aways:** a tall screenshot scrolls across all cut-aways together; a short one is fitted. A recording continues where the last cut-away stopped. The speaker stays in a round bubble with a yellow ring.
- **Captions** are 1-3 words (`caption.max_words`), split at punctuation, with one key word in yellow.

## Transcript
- **Engine:** faster-whisper. The model comes from `$WHISPER_MODEL` and defaults to `small.en`.
- **Cache:** the transcript is kept in `out/words.json`, keyed by the voice file's path, size and time, so it is reused until the voice changes.
