# Plan schema - reel-screen-callouts

`python scripts/callouts.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. The transcript cache (`words.json`) goes there too.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead and prints the new name.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `out` | file name | required | For example `callouts_v1.mp4` |
| `screen` | object | required | `src` (image or video), `ss` (video start, 0), `tag` (small source tag), `scroll` (`[[t, 0-1], ...]`, tall images only; 0 = top) |
| `voice` | path | none | Voice-over. Needed for word-timed callouts and captions |
| `seconds` | float | voice / recording length | Required for a screenshot without a voice |
| `accent` | list of words | auto | Caption key words shown on red pills |
| `callouts` | list | required | See below |
| `steps` | list | `[]` | `{"t" or "at", "text"}`. Numbered in time order; each chip stays until the next step; cut with "..." past 640 px |
| `face` | object | none | `{"src", "cx": 0.5, "cy": 0.4, "h": 0.3, "side": "right" or "left"}`. A 270 px round bubble that moves to the other corner when a callout would sit under it |
| `music` | object | none | `{"path", "start", "db": -22}`. `path` and `start` are required |
| `screen_audio` | bool | false | Keep the recording's own sound (-14 dB under a voice) |

## A callout
```json
{"at": "builders", "box": [60, 600, 520, 840], "label": "Kinetic style card", "zoom": true, "dur": 2.4}
```
- **`t` or `at`:** seconds, or a spoken word (`word#2` = the 2nd time it is said; needs a voice).
- **`box`:** `[x, y, w, h]` in source pixels, or 0-1 fractions.
- **`label`:** a short red label pill (about 32 characters or less).
- **`dur`:** seconds on screen (1.9, or until the next callout).
- **`zoom`:** `true` = the region fills about 78% of the window (max 2.6x), `false`, or a factor such as `1.8`.
- **`spot`:** `true` = dim outside the box to 38%.

## Transcript
- **Engine:** faster-whisper. The model comes from `$WHISPER_MODEL` and defaults to `small.en`.
- **Cache:** `out/words.json`, reused until the voice file changes.
