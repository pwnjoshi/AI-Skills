# plan.json

`autoplan.py` writes a first plan. Edit it by hand or with the AI, then preview.

```json
{
  "song": "song.wav", "dur": 11.0,
  "tempo": 129.2, "grid": [0.07, 0.534, 0.998, "..."],
  "segments": [
    {"t0": 0.0, "t1": 0.998, "mode": "hold", "clip": 18, "path": "...", "kind": "video", "src_t": 2.5},
    {"t0": 0.998, "t1": 1.056, "mode": "burst", "clip": 5, "path": "...", "kind": "photo", "src_t": 0.0}
  ],
  "texts": [
    {"text": "Ankhe", "t0": 9.1, "t1": 9.8, "style": "serif_red", "x": 370, "y": 560, "fx": null},
    {"text": "Beat", "t0": 6.94, "t1": 7.9, "style": "bold_red", "x": 540, "y": 1230, "fx": "fontswap"}
  ],
  "end_card": {"t0": 9.75, "text": "Kya?", "style": "end_bold", "colors": ["red", "cream"]},
  "grade": {"contrast": 1.06, "saturation": 1.08, "lut": null}
}
```

## grid
`grid` lists the beat times, nudged onto real drum onsets. **Every segment boundary must be a grid beat or an even subdivision of one** (1/2, 1/4, 1/8). This is what makes the edit hit the beat. If you hand-edit times, take them from the grid, then run `beatcheck.py` on the render.

## segments
Segments must tile `0 … end_card.t0` with no gaps, in order.

| key | meaning |
|---|---|
| `mode` | `hold`: one clip under a sung phrase, with a slow push-in. `burst`: a flash cut on a beat subdivision (1/8 beat ≈ 2 frames). `beat`: one clip per beat. |
| `clip` / `path` / `kind` | Ids from `clips.json`. `kind` is `video` or `photo`. |
| `src_t` | Where in the source video to start, in seconds. Ignored for photos. |

To swap a shot, change `clip`, `path` and `kind`, and also `src_t` for a video. To slow the edit down, merge bursts into one `beat` segment.

## texts
| key | meaning |
|---|---|
| `text` | Must be a user-confirmed lyric. |
| `t0` / `t1` | When the text appears and disappears. Usually the word's start, and the end of its line. |
| `style` | `serif_red` (big red italic), `serif_white` (small white italic), `bold_red`, `deva_white`, `end_bold`. Defined in `style.json`. Devanagari text switches to the Devanagari font automatically. |
| `x`, `y` | Centre of the text in the 1080x1920 frame. Keep y between 250 and 1500 (Instagram UI) and off faces. |
| `fx` | `null`, or `fontswap` (alternates bold sans and serif italic every 3 frames). |
| `size`, `color` | Optional overrides for the style. |

## Layouts autoplan uses
Autoplan rotates through these per lyric line:
- **stagger:** words scattered down the frame, alternating big red and small white.
- **center:** one word at a time at the same spot.
- **fontswap:** a bold red flickering word.

Lines with Devanagari always use `center`.
