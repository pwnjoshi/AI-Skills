# QA guide: finding and removing bad audio

## What `qa.py` reports
- **Loud non-word sounds:** anything louder than −24 dB that lasts at least 40 ms and falls outside the whisper words (±60 ms). Usually a cough, breath, click or hand noise.
- **Repeated words:** a sign of a stutter or a doubled phrase ("so next year so next year").
- Whisper also hides some problems. Read the transcript for words that belong to a different take (e.g. "next week." at the start of a take).

## Reading `--spec` images
| pattern | meaning |
|---|---|
| horizontal harmonic stripes | speech, keep |
| vertical broadband smear | cough / breath, cut |
| thin full-height line | click at an old cut, cut or cover with a paper scene |
| low rumble at the bottom only | wind or handling, usually fine after the highpass in the mix |

## Cutting with `fix.py`
- Leave about 40 ms of margin before the next word, or its first consonant gets clipped (e.g. "grantees" lost its "g").
- After each fix, re-run `qa.py`. All times after a cut shift earlier.
- At take ends, everything after the last word + 0.35 s goes (the hand reaching for the phone). `cut.py` does this already, so check only when a take sounds cut off.
- Whisper output varies between runs. If a word seems to disappear after a fix, re-transcribe just that range before assuming audio was lost.
