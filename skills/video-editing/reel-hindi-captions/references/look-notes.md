# Look notes - Hindi / Hinglish captions

What makes this look work. This is a description of a common short-form vlog caption pattern, not a copy of anyone's reel.

## Captions
- **Short groups:** 2-4 words at a time, big (about 90 px on a 1080 px wide frame), bold Devanagari, white with a dark stroke and a soft drop shadow, so they read on any background.
- **Lower third:** the captions sit at chest height, below the face and above the platform's username area.
- **Entry:** each group pops in with a small overshoot (from about 86% scale) and a quick fade, so cuts between groups feel lively, not flickery.

## Key word
- **One per caption:** the word that carries the meaning (a number, a price, the new idea) pops into a yellow rounded box with dark text, tilted a couple of degrees. The box lands a beat after the group, timed to when the word is said.
- **Alternative:** the key word simply turns yellow (`highlight: color`), which is calmer for long reels.

## Text shaping
- **Devanagari must be shaped:** vowel signs such as ि are drawn before their consonant, and conjuncts like क्ष, फ्र join. Plain image libraries without a shaping engine get this wrong, which looks broken to native readers. The renderer shapes text with ffmpeg drawtext (harfbuzz) for that reason.
- **Mixed scripts:** Hinglish lines (English words inside Devanagari) are fine; Latin words are drawn by the same font.

## Frame and sound
- **Title pill:** a small dark rounded pill with a yellow dot at the top names the place or topic. It stays for the whole reel.
- **Warm grade:** a slight warm tint, lifted blacks and a soft vignette give the vlog feel without hiding skin tones.
- **Sound:** a soft pop on each key word (optional), music low under the voice, final mix at -14 LUFS.

## Common mistakes
- **Guessing the Hindi from audio:** ask for the exact lines; machine transcription of Hindi is often wrong or in the wrong script.
- **Long lines:** a caption is not a paragraph; split at commas.
- **Several key words per caption:** the box stops meaning anything.
