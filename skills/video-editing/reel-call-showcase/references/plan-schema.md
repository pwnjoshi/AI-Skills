# Plan schema - reel-call-showcase

`python scripts/showcase.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. The preview sheet and the transcript cache (`words.json`) go there too.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `voice` | path | required | Voice audio (may be the host video). Its length sets the reel length |
| `seconds` | float | voice length | Render length |
| `out` | file name | required | For example `call_showcase_v1.mp4` |
| `accent` | list of words | `[]` | Single caption words shown in green serif italic (matched lowercase, without punctuation) |
| `cams` | list of 2 | required | See below. Left tile first |
| `screen` | object | required | See below |
| `music` | object | none | `{"path", "start", "db"}`. All three are required, for example `"db": -22` |

## A cam
```json
{"src": "takes/host.mp4", "name": "Host", "speaker": true, "mirror": false, "tint": [200, 225, 255]}
```
- **`src`:** the cut cam video; it plays from second 0.
- **`name`:** the name-tag text (required).
- **`speaker`:** the green ring shows on this tile while the voice is loud (default false).
- **`mirror` / `tint`:** flip horizontally / multiply by an RGB colour. Used for a placeholder guest.

## The screen
```json
{"src": "assets/demo/page.png", "url": "example.com", "scroll": [[0, 0], [2.6, 0], [3.4, 0.3], [5.2, 0.3], [6.2, 0.62]]}
```
- **`src`:** a tall image (PNG / JPG) that scrolls, or a video (MP4 / MOV) that plays.
- **`url`:** the address-bar text (default `localhost`).
- **`scroll`:** `[[t, fraction 0-1], ...]`, default `[[0, 0]]`. Write a start key, then pairs: hold until `t1`, arrive at `t2`. Moves are eased. A click plays at the 2nd, 4th, ... key times (the move starts).

## Transcript
- **Engine:** faster-whisper. The model comes from `$WHISPER_MODEL` and defaults to `small.en`.
- **Cache:** `out/words.json`, reused until the voice file changes.
