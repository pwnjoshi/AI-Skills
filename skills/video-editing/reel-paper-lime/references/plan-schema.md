# plan.json schema

```json
{
  "timeline": "timeline.json", "base": "base.mov", "voice": "voice.wav",
  "music": {"path": "assets/music.wav", "start": 80, "db": 0},
  "sfx": {"whoosh": "assets/sfx/whoosh.mp3", "pop": "assets/sfx/pop.mp3", "end": "assets/sfx/end.mp3"},
  "chunks": [ ... ],
  "scenes": [ ... ],
  "end_card": {"pre": "See you in", "title": "Las Vegas.", "sub": "Free live session · link in bio"}
}
```
- Paths are relative to the plan file.
- `music`, `sfx` and `end_card` are optional.

## chunks (captions)
List them in spoken order and make them cover every spoken word.

| key | meaning |
|---|---|
| `small` | Lead-in line. It fills in word by word as it is spoken, and unspoken words show faint. |
| `big` | The keyword: lime on head shots, ink on paper scenes. A `\|` forces a line break. |
| `hide` | `true` hides the caption when a paper scene already shows the words. |
| `pill` | `true` puts the big line in a lime pill. Use it for at most one name per reel. |

- Fix whisper spellings in the text, for example "alone" for "a loan" and "re:Invent." for "re -invent.". Timing still comes from the audio.
- Keep `small` under about 7 words and `big` to 1–3 words.

## anchors (`at`, `type_from`, `stamp_at`, ...)
- `"k:j"` is the start of word `j` of chunk `k`. Count from 0, small words first, then big words.
- `"k:j-0.04"` or `"k:j+0.2"` adds an offset in seconds.
- A number means seconds after the scene starts. If you leave it out, the element appears at the scene start.
- Put a card on the word it illustrates.
- Adding or removing a chunk shifts every later anchor, so re-check the anchors afterwards.

## scenes (exactly one per take, in order)

| kind / type | keys | good for |
|---|---|---|
| `head` | `overlays: [...]` | speaker on camera |
| overlay `card` | `lines:[{text,size,color,track}]`, `theme` dark\|lime, `check`, `icon`, `x`, `y`, `at` | price, year, role, "Link in bio" |
| overlay `text` | `text`, `size`, `color`, `x`, `y`, `at` | arrow "→" between two cards |
| overlay `live` | `title`, `sub`, `sticker`, `at` | event / live session announcement |
| `paper` `facecard` | `crop_y` | calm intro line |
| `paper` `giant` | `pre{text,at,size}`, `word{text,at,size}`, `post{text,at,size}`, `bg` | one emphasised word |
| `paper` `rows` | `rows:[{icon \| mark:"check"/"x", text, right, strike, at}]` | lists, cost stacks, who it's for |
| `paper` `badge_counter` | `prefix`, `value`, `suffix`, `at` | a number that counts up |
| `paper` `document` | `title`, `subtitle`, `fields`, `type_from`, `type_to`, `highlight{at,line}`, `stamp`, `stamp_at` | application, form, result |
| any scene | `then:[{at, kind, type, ...}]` | switch to another scene mid-take |

- **Colour names:** `lime`, `ink`, `white`, `muted`, `grey`, `olive`, `light`, `red`, or `[r,g,b]`.
- **Backgrounds (`bg`):** `paper`, `grid`, `blob`, `corner`.
- **Card placement:** keep head-shot cards near `y` 290–300, above the head. Captions sit at y ≈ 1330.

## Choosing scenes
- **Paper scene:** use one where the face cut looks bad (a jump, or a hand in frame), and wherever a list, number or process is explained.
- **Head scene:** use one for emotion, personal claims and the CTA.
- **Variety:** don't use the same paper type twice in a row unless it continues the same list (use `then`).
