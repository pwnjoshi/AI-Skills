# Known pitfalls

- **Off-beat cuts:** the main way this style fails. Causes found in testing:
  - bursts chopped every N frames from wherever the beat started, instead of on beat subdivisions;
  - held shots starting when a lyric word starts, between beats;
  - beat tracking on the full mix, where vocals smear it.

  The planner now beat-tracks on the drums only, nudges beats onto real onsets, and cuts only on the grid. `beatcheck.py` proves it on the rendered file. One frame (33 ms at 30 fps) is the best achievable precision.

- **Lyrics:** whisper invents words on sung audio, even with the vocals separated. The draft is only for finding where singing happens. The real words always come from the user.
- **Wrong line placement:** `--text` puts lines into sung regions in order. If backing vocals or ad-libs create extra regions, pin the line with `[start-end]`.
- **Devanagari and other complex scripts:** text is drawn by ffmpeg with HarfBuzz shaping, so conjuncts like क्क render correctly. Pillow alone breaks them. If an ffmpeg build lacks `--enable-libharfbuzz`, conjuncts break again, so check `ffmpeg -version`.
- **Faces:** on OpenCV 4 faces are detected automatically. OpenCV 5 dropped the built-in face detector. Either put `face_detection_yunet.onnx` (from the OpenCV model zoo) in `assets/models/`, or text goes to a safe lower position. Always check the preview.
- **Sideways photos:** photos without EXIF rotation can appear sideways. Exclude them, or rotate them first.
- **Private images in photo folders:** ID cards, password screens and documents often sit next to normal photos. The clip sheet review is mandatory.
- **Bursts:** a 2-frame flash of a private image is still visible to anyone who pauses the video. Check burst clips too.
- **Instagram sync (trending mode):** the in-app sound picker may not let you set an exact sub-second start. If sync is off, re-run `song.py` with `--start` on a whole second and re-render.
