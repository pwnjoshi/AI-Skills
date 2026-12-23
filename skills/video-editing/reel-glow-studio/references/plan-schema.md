# Plan schema - reel-glow-studio

`python scripts/looks.py PLAN.json [--preview] [--style FILE]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.
- **Style:** `style.json` in the skill folder, or the file given with `--style`.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `look` | string | `"glow"` | Must be `"glow"` for this skill |
| `video` | path | required | Cut talking-head video (cover-cropped to 1080x1920) |
| `voice` | path | required | Voice audio (may be the same file as `video`) |
| `out` | file name | required | For example `glow_v1.mp4` |
| `seconds` | float | voice length | Render length |
| `face` | object | `{"cx": 0.5, "cy": 0.42, "h": 0.3}` | Face centre and height as fractions of the frame. Centre of the light, the arcs (radius ~0.66-0.78 x `h`), the curved text (0.8 x `h` above the face) and the end-card crop |
| `accent` | list of words | `[]` | Caption words shown upper-case in glowing amber. In a phrase without one, a number, else the longest non-filler word is picked |
| `events` | list | `[]` | See below |
| `end_word` | string | none | Adds the circle end card for the last `end.secs` (1.8 s) with this word upper-cased in a gold gradient, plus a shimmer |
| `end_line` | string | none | Small line under the end word (only with `end_word`) |
| `music` | object | none | `{"path", "start", "db"}`. All three are required, for example `"db": -22` |

## An event
```json
{"type": "curve", "at": "walked", "text": "walked in twice, for free"}
{"type": "panel", "at": "grant", "text": "GRANT"}
```
| Key | Meaning |
|---|---|
| `type` | `curve` (text on an arc over the head, letters appear one by one) or `panel` (tilted dark panel with a big orange gradient word) |
| `at` / `nth` | The spoken word it starts on, and which time it is said (1 = first). Case and punctuation are ignored |
| `offset` | Optional shift in seconds |
| `dur` | Seconds on screen. Defaults: curve 2.3, panel 1.6 |
| `text` | The text. Panel text is upper-cased and shrinks to fit (min 70 px) |

Every event also makes the glow arcs flare.

## Transcript
- **Engine:** faster-whisper. The model comes from `$WHISPER_MODEL` and defaults to `small.en`.
- **Cache:** the transcript is kept in `out/words.json`, keyed by the voice file's path, size and time, so it is reused until the voice changes.
