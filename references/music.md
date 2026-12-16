# Free background music

## 1. Generated music (default, zero licensing risk)

`--bgm gen:calm | gen:bright | gen:lofi`, or `shorts.py bgm --mood lofi --out file.wav` to make a file. Built from sine waves and noise by `scripts/bgm_synth.py`: no samples, no recordings, so nobody owns it and it can't trigger copyright claims. `--seed` changes key and melody.

| mood | feel | good for |
|---|---|---|
| calm | soft pads, no drums, 72 bpm | talks, tutorials, quiet scenery |
| bright | pop chords, light beat, 104 bpm | workouts, product demos, upbeat vlogs |
| lofi | warm jazzy chords, boom-bap, crackle, 78 bpm | cafés, study, daily life |

## 2. Tracks the user downloads into `Shorts/bgm/`

Point the user to libraries that allow use in social videos, and tell them to keep the download page or licence note:

- **YouTube Audio Library** (YouTube Studio → Audio Library): free. Some tracks require attribution: put the credit line in the post caption.
- **Pixabay Music** (pixabay.com/music): free under the Pixabay Content License, no attribution needed. Content ID claims can still happen with some tracks; they can usually be disputed with the licence page.
- **Free Music Archive** (freemusicarchive.org): per-track Creative Commons licences. Use CC0 or CC BY (credit the artist); avoid NC (non-commercial) for business accounts and ND.

Mono, stereo, mp3, wav, m4a all work; the track loops to the clip length and fades in and out.

## 3. Not allowed

Commercial songs (K-pop, chart hits, film scores) without a licence. If the user wants a popular song, suggest adding it inside Instagram or TikTok from their in-app music library after uploading: the platform licenses those. In that case render with `--bgm none` and remind them to lower the original sound in the app if needed.
