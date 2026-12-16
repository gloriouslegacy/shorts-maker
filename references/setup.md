# Setup per OS

Ask the user before installing anything. After installing, open a new terminal (PATH changes only apply to new shells), then run `shorts.py check` again.

## macOS

```bash
# Homebrew, if `brew` is missing. Afterwards run the "Next steps" lines it prints.
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

brew install ffmpeg-full uv        # ffmpeg-full has libass; the plain `ffmpeg` formula does not
uv tool install mlx-whisper        # Apple Silicon (M1 and later)
# uv tool install whisper-ctranslate2   # Intel Macs instead
uv tool update-shell
```

`ffmpeg-full` is keg-only (not linked into PATH); the script looks for it at `/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg` and `/usr/local/opt/ffmpeg-full/bin/ffmpeg`. If it lives elsewhere, set `SHORTS_FFMPEG` to its full path.

## Windows (PowerShell)

```powershell
winget install --id Git.Git -e          # Claude Code needs Git for Windows
winget install --id Gyan.FFmpeg -e      # full build, includes libass
winget install --id astral-sh.uv -e
# open a new PowerShell window, then:
uv tool install whisper-ctranslate2
uv tool update-shell
```

## Linux (Ubuntu/Debian)

```bash
sudo apt update && sudo apt install -y ffmpeg      # distro ffmpeg includes libass
curl -LsSf https://astral.sh/uv/install.sh | sh
uv tool install whisper-ctranslate2
uv tool update-shell
```

Other distros: install ffmpeg with the package manager (Fedora needs RPM Fusion for a full ffmpeg).

## Speed on Windows/Linux

whisper-ctranslate2 runs on CPU by default. With an NVIDIA GPU it can use CUDA (needs the CUDA 12 cuBLAS and cuDNN 9 libraries); test with `--device cuda` on the command line before relying on it. Without a GPU, `--model small` or `medium` cuts transcription time a lot. To force a backend, set `SHORTS_WHISPER=mlx` or `SHORTS_WHISPER=ct2`.

## Optional tools

Install only when a clip needs them, and tell the user they are large (PyTorch, hundreds of MB to a few GB).

- **DeepFilterNet** (strong noise removal; used by `--denoise strong`): `uv tool install deepfilternet`. It provides the `deepFilter` command. Recent torchaudio releases removed modules it imports; if `deepFilter --help` fails with a torchaudio import error, reinstall pinned: `uv tool install deepfilternet --python 3.10 --with "torch<2.1" --with "torchaudio<2.1"`. If that still fails, skip it: `strong` falls back to a heavier ffmpeg chain.
- **Demucs** (separates voice from background music; used by `--music`): `uv tool install demucs`. If its run fails with a torchaudio backend error, add `--with soundfile`.

## Assets bundled with the skill

- `assets/fonts/Pretendard-*.otf`: Pretendard by Kil Hyung-jin, SIL Open Font License 1.1 (`assets/fonts/LICENSE-Pretendard.txt`). Copied next to each clip's captions so libass finds it on every OS. If the folder is empty, captions fall back to Apple SD Gothic Neo, Malgun Gothic or Noto Sans CJK KR.
- `assets/rnnoise/sh.rnnn` (speech in recording noise) and `cb.rnnn` (general signal in recording noise): RNNoise models from GregorR/rnnoise-models, which states the models are not subject to copyright. If they're missing, denoising falls back to ffmpeg `afftdn`.
