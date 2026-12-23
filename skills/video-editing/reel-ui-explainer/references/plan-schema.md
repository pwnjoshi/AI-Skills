# Plan schema - reel-ui-explainer

`python scripts/explainer.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. The transcript cache (`words.json`) goes there too.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `video` | path | required | Cut 9:16 talking-head video |
| `voice` | path | required | Voice audio (may be the same file as `video`) |
| `out` | file name | required | For example `ui_explainer_v1.mp4` |
| `seconds` | float | voice length | Render length |
| `accent` | list of words | `[]` | Big yellow words. A caption with none gets one auto key word |
| `face` | object | `{"cx": 0.5, "cy": 0.46, "h": 0.31}` | Face centre and height as fractions of the frame (all three keys). Sharp area during the chip blur and the corner-bubble crop |
| `beats` | list | required | See below, in spoken order |
| `music` | object | none | `{"path", "start", "db"}`. All three are required, for example `"db": -22` |

## A beat
```json
{"at": "one", "type": "chip", "label": "Style catalog", "icon": "1", "dur": 1.6, "x": 0.5, "y": 0.2}
{"at": "two", "type": "paper", "title": "Plan file", "dur": 1.7}
```
- **Common:** `at` (spoken word), `type` (`chip` or `paper`), `dur` (seconds, required), `offset` (seconds, default 0), `nth` (the n-th time the word is said in the whole transcript; without it the search continues after the previous beat).
- **`chip`:** `label` (required), `icon` (1-2 characters, default a dot), `x` (0.5), `y` (0.3), `rot` (-3 degrees).
- **`paper`:** `title` (required), `blocks` (list of `bar` / `card` / `row`, default bar, card, card, row, row), `cursor` (default true).

## Transcript
- **Engine:** faster-whisper. The model comes from `$WHISPER_MODEL` and defaults to `small.en`.
- **Cache:** `out/words.json`, reused until the voice file changes. Split numbers ("$2" ",000") are joined.
