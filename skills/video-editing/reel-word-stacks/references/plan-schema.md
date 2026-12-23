# Plan schema - reel-word-stacks

`python scripts/stacks.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `video` | path | required | Cut 9:16 talking-head video |
| `voice` | path | required | Voice audio (may be the same file as `video`) |
| `out` | file name | required | For example `stacks_v1.mp4` |
| `seconds` | float | voice length | Render length |
| `face` | object | `{"cx": 0.5, "cy": 0.42, "h": 0.3}` | Face centre and height as fractions of the frame. Drives the stack band, the punch-zoom centre and the icon side |
| `accent` | list of words | `[]` | Caption words shown in the accent colour |
| `stacks` | list | required | See below |
| `icons` | list | `[]` | `{"at": word, "nth": 1, "src": PNG, "dur": 1.8}` |
| `music` | object | none | `{"path", "start", "db"}`. All three are required, for example `"db": -22` |

## A stack
```json
{"at": "most", "nth": 1, "lines": ["MOST PEOPLE", "PAY", "$2,000"], "dur": 2.5, "offset": 0.0}
```
- **`at` / `nth`:** the spoken word the stack starts on, and which time it is said (1 = first).
- **`lines`:** 1-4 short caps lines. Only the first 4 are used.
- **`dur`:** optional. The stack holds 1.5 s after its last line, or until the next stack starts.
- **`offset`:** optional shift, in seconds.

## Timing
- **Line 1** lands on the anchor word.
- **Each later line** lands when its own first word is spoken within the next `sync_window` (14) words. Otherwise it lands 0.14 s after the previous line.
- **A line that would start after its stack ends** is dropped with a warning.

## Slams and strikes
- **Slams:** a line slams in only if it holds a real number token: currency (`$2,000`), a percent, a thousands comma, or 3+ digits (`2026`). `WEB3` and `TOP 10` do not slam. Prefix `#` to force a slam (`#TOP 10`).
- **Strikes:** a line ending in ` x` (for example `"PAID x"`) gets a red X strike, and the `x` is not drawn.

## Transcript
- **Engine:** faster-whisper. The model comes from `$WHISPER_MODEL` and defaults to `small.en`.
- **Cache:** the transcript is kept in `out/words.json`, keyed by the voice file's path, size and time, so it is reused until the voice changes.
