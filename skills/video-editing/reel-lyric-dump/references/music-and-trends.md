# Music: trending songs and licensing

## Why the posted file has no music in trending mode
- Instagram licenses its music library only for sounds added **inside the app**.
- A commercial song baked into an uploaded file is often muted, blocked or limited, and it does not count as using the trending sound.
- So in trending mode the skill uses the song only to time cuts and lyrics:
  1. The user posts `_post.mp4` (no music).
  2. They add the same song in Instagram's audio picker.
  3. They set its start to the section start from `song.json`.
  4. Then they check sync in the in-app preview.

## Finding trending songs
- There is no public Instagram API for trending audio. **Never scrape Instagram or log in with the user's account.**
- Use public sources instead. Do a web search for "trending Reels audio this week" plus the user's country, language or genre, and read round-ups from social-media marketing sites or music charts.
- Note each source's date: trends change weekly.
- Suggest 3–5 songs. For each: title and artist, why it fits the user's footage (mood, tempo, a hook line that matches the story), and the source link.
- Tell the user to confirm in the Instagram app. Trending sounds show an upward arrow (↗) in the audio picker, and the sound's page shows how many reels use it. A rising sound with fewer uses is a better pick than a saturated one.

## Getting the audio for timing
- The user provides the file: their own purchase or download, or a recording of the song that they have access to. The skill doesn't download songs from unofficial sites.
- In trending mode the file never leaves the user's computer and is not in the posted video.

## Licensed mode
- Bake music into the file only when the user owns it or has a licence: their own music, a royalty-free library they subscribe to, or tracks whose licence file they have.
- Do not use tracks from folders marked as unverified or with no known source.
- Some libraries (e.g. Freepik, Pixabay) have attribution or platform conditions. Tell the user what the licence file says.
