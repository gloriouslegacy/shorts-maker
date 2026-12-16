# Platform specs

All three take the same file, so render once.

| | Instagram Reels | YouTube Shorts | TikTok |
|---|---|---|---|
| Frame | 9:16, 1080×1920 | 9:16, 1080×1920 | 9:16, 1080×1920 |
| Length | up to 3 min | up to 3 min | up to 10 min in app |
| Sweet spot | 15–45 s | 15–45 s | 15–45 s |

Limits change; if the user asks about a specific limit, say it was true when this skill was written and they should check the app.

Output from `render`: H.264 High, yuv420p, 30 fps, CRF 20, AAC 192 kb/s 48 kHz stereo, loudness normalised to about -14 LUFS, `+faststart`.

## Safe areas on a 1080×1920 frame

The apps draw buttons and text over the video:

- **Top ~250 px**: status bar, "Reels" header, camera button. Titles start at y≈250.
- **Right ~170 px**: like, comment, share, audio buttons, lower half especially. Captions keep a 170 px right margin.
- **Bottom ~420 px**: account name, post caption, audio ticker. Captions sit with their bottom edge about 600 px above the frame bottom.

The `screen` layout puts the recording at y≤460 so a 16:9 screen ends around y≈1070, leaving room for two caption lines below it.

## Post captions

Instagram allows long captions but shows only the first line or so before "more". Put the hook first. 3–5 specific hashtags beat a wall of generic ones.
