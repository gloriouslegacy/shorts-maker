<p align="right">
  <a href="README.md"><img alt="한국어" src="https://img.shields.io/badge/%ED%95%9C%EA%B5%AD%EC%96%B4-8b949e?style=for-the-badge"></a>
  <a href="README.en.md"><img alt="English" src="https://img.shields.io/badge/English-2ea44f?style=for-the-badge"></a>
</p>

# shorts-maker

A [Claude](https://claude.ai) skill that turns the videos you've shot into 9:16 vertical shorts ready for Instagram Reels, YouTube Shorts and TikTok. Every tool it uses is free, and your video never leaves your computer.

**Usage guide (setup to upload, with example prompts; in Korean): https://gloriouslegacy.github.io/shorts-maker/**

## What it does

> **Drop in a video and say “make it a short”.** It runs start to finish without asking questions, choosing the clip, layout, title and background music on its own. It can also process a whole folder of new videos in one go.

- **Noise removal**: removes air-conditioning hum, wind and keyboard clicks and evens out loudness (RNNoise, DeepFilterNet when needed). Background music under the voice can be separated with Demucs.
- **Automatic captions**: transcribes with Whisper and burns in large captions that highlight each word as it's spoken. Lines Whisper invents during silence are filtered out.
- **Vertical reframing**: keep, crop to the person, screen-recording layout (title above, captions below) or blurred background. Sideways phone footage is turned upright.
- **Highlight picking**: finds 15–45 s moments in long videos; you choose which ones to make, or let it pick.
- **Free background music**: synthesizes copyright-free music on the spot (calm, bright, lo-fi), or uses tracks you downloaded. Music ducks automatically while someone speaks.
- **Output**: 1080×1920 30 fps MP4, SRT subtitles, and a post caption with hashtags.

The defaults are tuned for Korean (transcription language, caption line length and font). Other languages work by asking Claude to use them; Whisper supports about 100.

## Install

You need a Mac, Windows or Linux computer and a paid Claude plan (Pro or above). Step-by-step instructions for each OS are in the [guide](https://gloriouslegacy.github.io/shorts-maker/#setup).

```bash
# macOS / Linux
git clone https://github.com/gloriouslegacy/shorts-maker.git ~/.claude/skills/shorts-maker
```

```powershell
# Windows (PowerShell)
git clone https://github.com/gloriouslegacy/shorts-maker.git "$HOME\.claude\skills\shorts-maker"
```

Then ask Claude Code “Check that shorts-maker is ready to use”. It finds missing tools (ffmpeg, Whisper) and helps install them.

| | macOS | Windows | Linux |
|---|---|---|---|
| ffmpeg | `brew install ffmpeg-full` | `winget install Gyan.FFmpeg` | `apt install ffmpeg` |
| Transcription | mlx-whisper (Apple Silicon), faster-whisper (Intel) | faster-whisper | faster-whisper |

In the Claude desktop app, use the **Code** tab and drag the video file into the message box; a plain chat can't run the tools on your computer.

## Usage on a Pro plan

Noise removal, transcription and rendering run locally and don't count against your Claude usage; only the conversation does. Measured on Opus in December 2026 and scaled to Pro, one short in auto mode takes about 3.5% of the 5-hour window (roughly 25 shorts). Start a new session for each batch of videos and ask for everything at once to keep usage low.

## Layout

```
SKILL.md                workflow (the instructions Claude reads)
scripts/shorts.py       check · add · prepare · render · bgm · preview · pending
scripts/bgm_synth.py    copyright-free music synthesizer (standard library only)
references/             per-OS setup, platform specs, music licensing, troubleshooting
assets/fonts/           Pretendard (SIL OFL 1.1)
assets/rnnoise/         RNNoise noise-reduction models
docs/index.html         usage guide (GitHub Pages)
```

The scripts use only the Python standard library, so `uv run --no-project python scripts/shorts.py ...` or plain `python3` works.

## License

Code is MIT. The bundled Pretendard font is under the SIL Open Font License 1.1, and the RNNoise models are stated by their source repository to be not subject to copyright. See [LICENSE](LICENSE).
