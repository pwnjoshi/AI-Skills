# Video editing skills

Every skill renders a 1080x1920 (9:16) MP4 mixed to -14 LUFS, with a `--preview` sheet to check before the full render. Each folder has `examples/preview.jpg`; muted demo GIFs are in [`docs/demos/`](../../docs/demos/).

## Talking head

| Skill | Input | Output |
|---|---|---|
| [reel-paper-lime](reel-paper-lime/) | Raw talking-head / selfie phone takes | Tight cuts at 1.1x, karaoke captions with lime keywords, head shots alternating with paper line-art scenes, pop-in cards, end card |
| [reel-word-stacks](reel-word-stacks/) | Cut 9:16 talking head + voice, stack lines tied to spoken words | Huge mixed-colour caps stacks landing on spoken words, number slams, X strikes, icon pop, small captions |
| [reel-kinetic-redwhite](reel-kinetic-redwhite/) | Cut 9:16 talking head + voice, "spoken word → BIG TEXT" beats | Red/white slab words, face panels, mono / red-pop / duotone looks, captions |
| [reel-story-yellow](reel-story-yellow/) | Cut 9:16 talking head + voice, keywords, chapter / bubble lines | Side word captions with yellow handwritten keywords, comic bubbles, chapter pills, halftone panel |
| [reel-editorial-serif](reel-editorial-serif/) | Cut 9:16 talking head + voice, optional photos | Soft warm reel with mixed sans / italic-serif captions, header, pill labels, punch words, photo cards |
| [reel-glow-studio](reel-glow-studio/) | Cut 9:16 talking head + voice | Dark teal/orange reel with glow arcs, curved text, tilted word panels, circle end card |
| [reel-headline-frame](reel-headline-frame/) | Cut talking head + voice, title, optional screenshot / recording | Black-frame explainer: fixed title, rounded video window, numbered checklist pills, screen cut-aways |
| [reel-ui-explainer](reel-ui-explainer/) | Cut talking head + voice | Two-tier yellow captions, numbered chips, paper phone cut-aways |
| [reel-song-cards](reel-song-cards/) | Cut 9:16 talking head + voice, item names, optional cover images | Warm lamp-lit reel with a title and cover cards stacking beside the head on spoken words |
| [reel-split-cam](reel-split-cam/) | Cut talking head + voice + 1-12 b-roll clips | Talking head on top, b-roll below cut on spoken words, captions on the divider, full-frame swaps |
| [reel-hindi-captions](reel-hindi-captions/) | Cut 9:16 talking head + voice + typed Hindi / Hinglish lines | Devanagari word-group captions with a yellow key-word box, title pill, warm grade |
| [reel-podcast-clip](reel-podcast-clip/) | Two cameras (or one wide shot + crop boxes) + mixed audio | Stacked / speaker-cut / auto podcast clip with active-speaker glow and speaker-coloured captions |

## Screens and websites

| Skill | Input | Output |
|---|---|---|
| [reel-screen-callouts](reel-screen-callouts/) | Screen recording or screenshot + voice (+ optional face take) | Tutorial with red callout boxes, punch zooms, step chips, captions, face bubble |
| [reel-call-showcase](reel-call-showcase/) | Host cam video + voice + full-page screenshot or recording | Call reel: two cam tiles, scrolling browser panel, green-accent captions |
| [reel-device-showcase](reel-device-showcase/) | Full-page screenshots, or a screen + b-roll clips | Website in desktop + phone mockups, or a typed title + tilted screen card |
| [reel-compare-panels](reel-compare-panels/) | Two clips (+ optional song) | Side-by-side panels on paper, or an A-to-B wipe / flash reveal |
| [reel-timeline-overlay](reel-timeline-overlay/) | 1-8 clips + SFX layer times (+ optional song) | Drawn editor timeline whose SFX blocks pop in as each sound plays |

## Clips and music

| Skill | Input | Output |
|---|---|---|
| [reel-examples-breakdown](reel-examples-breakdown/) | 1-9 clips + labels (+ optional intro and music) | Black-frame list reel: clips in a rounded window, numbered pills, progress dots, beat-snapped cuts |
| [reel-meme-letterbox](reel-meme-letterbox/) | One clip (two for a swap) + text | Letterboxed clip on black with meme text or a comment card, optional punch / swap / captions |
| [reel-travel-montage](reel-travel-montage/) | 3+ travel / event clips + a song | Beat-cut trip or year recap: masked year, gold titles, split screen, flash or break-apart cuts |
| [reel-property-tour](reel-property-tour/) | 3+ shots of one place + a song (+ labels) | Calm labelled tour: push-ins, one bold label per shot, dark end card |
| [reel-anchor-word](reel-anchor-word/) | 3+ clips, one word, an end question, a song | One fixed word over beat-cut duotone / graphic backgrounds, ending on a question card |
| [reel-type-stack](reel-type-stack/) | Clips or stills, a song, short lines | Serif / sans lines stacking on the beat over dimmed footage, odometer year, repeat wall |
| [reel-roadmap-cards](reel-roadmap-cards/) | 2+ b-roll clips, a song, 1-9 steps | Moody b-roll with ticket-style step cards, header pill, progress dots, CTA |
| [reel-scrapbook-vlog](reel-scrapbook-vlog/) | Clips (+ stills), a song or fixed timing | Cozy paper-frame vlog with photo stickers, handwritten captions, place / date stamp |
| [reel-manifesto](reel-manifesto/) | Clips + short true sentences + a song | Quiet cinematic text cards and graded HUD footage with letterbox and grain |

## No footage

| Skill | Input | Output |
|---|---|---|
| [reel-fast-doc](reel-fast-doc/) | Card lines, optional photos / screenshots, a song | Beat-cut doc explainer: highlight words, number slams, B&W glitch stills, article cards |
| [reel-portfolio-type](reel-portfolio-type/) | True numbers / words / tools, a portrait, optional music | No-footage portfolio typography: count-up, typed hello, swap words, dark-mode flip, halftone end card |
| [ad-product-motion-2d](ad-product-motion-2d/) | 1-4 transparent product PNGs, brand, headline | 2D product spec-ad: headlines, number slam, carousel, UI cards, logo wipe |

**Needs:** Python 3.10+ and ffmpeg. Each skill's `scripts/setup.ps1` (Windows) or `scripts/setup.sh` (macOS/Linux) installs the Python packages, writes simple synthesised sound effects to `assets/sfx/` and checks that everything is ready. Fonts are looked up on Windows, macOS and Linux with fallbacks; put your own in `assets/fonts/` or set `FONT_DIR`.

**Tested:** every skill was rendered end to end on Windows 11. `tools/smoke_test.py` runs every example plan in `--preview` mode on generated media; CI (`.github/workflows/smoke.yml`) runs it on Linux, macOS and Windows.

**Own transcript:** set `REEL_WORDS_JSON` to a JSON file (`{"words": [{"w": "word", "t0": 1.2, "t1": 1.5}, ...]}`) and the speech-driven skills use it instead of running Whisper.

**Reference reels are not in this repo.** The looks were studied from other creators' reels; only written look notes (`references/look-notes.md`) are published. If you keep your own reference stills, put them in a skill's `references/local/` folder (git-ignored); the skills tell the agent to look there.

Use only music, sound effects, fonts and footage you own or have a licence for. Never put invented numbers, names or results on screen.
