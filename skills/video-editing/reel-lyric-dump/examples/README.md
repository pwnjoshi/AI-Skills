# Reference reel (style source)

An 11-second trending-song photo dump, analysed frame by frame to build this skill. The video itself is not included.

| Time | What happens |
|---|---|
| 0–0.7 s | 2-frame flash cuts (≈15 shots) under single Devanagari syllables in small white type at the centre |
| 0.7–1.7 s | One held shot (mountain selfie) |
| 1.7–2.3 s, 3.4–4.7 s | More flash bursts on the beat |
| 5.7–6.3 s | "Sez on the": small white serif, staggered |
| 6.6–7.9 s | "Beat": big red word that flickers between bold sans and serif italic |
| 9.2–10 s | "Ankhe / khol / dekha / maine": red serif italic big, white serif small, scattered down the frame |
| 10–11.2 s | Black end card, "Kya?" flipping between red and cream on the beat |

Tempo ≈ 130–134 BPM. Cuts land on beats, and bursts land on the strongest hits.

## Test run (how the skill was verified)
- **Song:** the reference audio, 11 s section.
- **Lyrics:** `lyrics.py` isolated the vocals and found 4 sung regions. The whisper draft was unusable, as expected. Then the confirmed lines were timed with `--text`, two of them pinned.
- **Footage:** 58 personal photos and 2 videos. Ids for an ID card, a password screen, documents, posters and collages were excluded.
- **Plan:** 42 cuts (6 hold, 31 burst, 5 beat), 10 text cues, 27 clips.
- **Render:** 11 s at 1080x1920, about 50 s on a laptop CPU. Produced `_post.mp4` (no music) and `_preview.mp4` (with the song).

## Beat-sync test (after the grid planner)
Version 1 cut wherever a lyric or a fixed 2-frame burst happened. Only 12 of 41 cuts were on a beat, with a median offset of 67 ms, and it looked off. The grid planner fixed this:

| Footage | Planned cuts | On the beat grid | Found in render at the planned frame | Result |
|---|---|---|---|---|
| Photo dump (personal photos) | 27 | 27 | 27 | PASS |
| Travel videos (99 clips, Kathmandu) | 44 (6 hold, 32 burst, 6 beat) | 44 | 44 | PASS |

Tempo 129.2 BPM (464 ms per beat). Bursts split one beat into 8 pieces (58 ms each, about 2 frames).
