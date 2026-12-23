# Plan schema - reel-split-cam

`python scripts/splitcam.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. The transcript is cached there as `words.json`.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `video` | path | required | Cut talking-head video |
| `voice` | path | required | Voice audio (may be the same file as `video`) |
| `out` | file name | required | For example `splitcam_v1.mp4` |
| `seconds` | float | voice length | Render length |
| `face` | object | `{"cy": 0.42}` | Face centre height 0-1; the top window is centred on it. `cx` is accepted but ignored |
| `accent` | list of words | `[]` | Caption words drawn yellow and 8% larger (no auto pick) |
| `top_label` | string | none | Tag at the top left of the top panel |
| `bottom` | list | required, 1 or more | Bottom clips, see below |
| `swaps` | list | `[]` | Full-frame swaps, see below |
| `split` | float 0.3-0.7 | 0.5 | Divider height as a fraction of the frame |
| `music` | object | none | `{"path", "start", "db"}`; `db` defaults to -22 |

## A bottom clip
```json
{"src": "clips/expo_floor.mov", "ss": 3, "at": "walked", "label": "Expo floor", "cy": 0.5}
```
- **`src` / `ss`:** the clip and its start second (default 0).
- **`at` / `t`:** the spoken word (`"word"`, `"word#2"` = 2nd time said) or seconds where the clip comes in. The first clip always starts at 0; each clip runs until the next one.
- **`label`:** optional tag, shown at the top left of the bottom panel.
- **`cy`:** vertical framing of the clip, 0 = top, 1 = bottom (default 0.5).

## A swap
```json
{"at": "free", "dur": 0.9, "panel": "bottom"}
```
- **`at` / `t`:** when the swap starts.
- **`dur`:** hold time at full frame (default 1.2 s). It grows in 0.32 s and shrinks in 0.3 s.
- **`panel`:** `bottom` or `top` grows to full frame. Overlapping swaps are shortened.

## Sound
- **Voice:** the `voice` file, normalised with the mix to -14 LUFS.
- **SFX:** a click on each bottom cut, a whoosh on each swap (`sfx_for` in `style.json`).
