# Plan schema - reel-editorial-serif

`python scripts/looks.py PLAN.json [--preview] [--style FILE]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.
- **Style:** `style.json` in the skill folder, or the file given with `--style`.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `look` | string | `"editorial"` | Must be `"editorial"` for this skill |
| `video` | path | required | Cut talking-head video (cover-cropped to 1080x1920) |
| `voice` | path | required | Voice audio (may be the same file as `video`) |
| `out` | file name | required | For example `editorial_v1.mp4` |
| `seconds` | float | voice length | Render length |
| `face` | object | `{"cx": 0.5, "cy": 0.42, "h": 0.3}` | Face centre and height as fractions of the frame. Labels sit just above the head; cards fill the space above it |
| `header` | list of 2 strings | none | `[italic line, bold line]`. The bold line is upper-cased. Black on a bright background, else white. Fades while a punch or card is on |
| `accent` | list of words | `[]` | Caption words drawn big in italic serif. In a phrase without one, a number, else the longest non-filler word is picked |
| `accent_color` | string | `"cream"` | `cream`, `gold`, `rose`, `sky` or `forest` (unknown names fall back to cream) |
| `punch_accent` | bool | `true` | Punch words in the accent colour (`false` = white) |
| `events` | list | `[]` | See below |
| `music` | object | none | `{"path", "start", "db"}`. All three are required, for example `"db": -22` |

## An event
```json
{"type": "label", "at": "last", "text": "Last year"}
{"type": "punch", "at": "twice", "text": "TWICE"}
{"type": "card", "at": "conference", "src": "photos/your_photo.jpg"}
```
| Key | Meaning |
|---|---|
| `type` | `label` (black dot pill above the head), `punch` (big bold word near the top, the frame darkens slightly) or `card` (white-bordered tilted photo) |
| `at` / `nth` | The spoken word it starts on, and which time it is said (1 = first). Case and punctuation are ignored |
| `offset` | Optional shift in seconds |
| `dur` | Seconds on screen. Defaults: label 2.4, card 2.6, punch 1.3 |
| `text` | Label or punch text (punch is upper-cased and shrinks to fit) |
| `src` | Card image (PNG / JPG). Cards alternate sliding in from the right and the left |

## Captions
- Phrases of up to `caption.max_words` (5) words, split at punctuation. Plain words are small white sans; key words are big italic serif in the accent colour, on one shared baseline. A soft dark band sits behind them.

## Transcript
- **Engine:** faster-whisper. The model comes from `$WHISPER_MODEL` and defaults to `small.en`.
- **Cache:** the transcript is kept in `out/words.json`, keyed by the voice file's path, size and time, so it is reused until the voice changes.
