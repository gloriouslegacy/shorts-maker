# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `this ffmpeg has no libass` | macOS plain `ffmpeg` formula | `brew install ffmpeg-full` (script finds it), or set `SHORTS_FFMPEG` |
| `command not found` / `not recognized` for ffmpeg, uv, mlx_whisper, whisper-ctranslate2 | new PATH not loaded | open a new terminal; run `uv tool update-shell`; on macOS make sure Homebrew's "Next steps" lines were run |
| first `prepare` very slow | Whisper model download (1–3 GB) | wait once; later runs reuse it |
| transcription slow on Windows/Linux/Intel | CPU inference | `--model small` or `medium`; NVIDIA GPU, see setup.md |
| captions have invented lines ("안녕하세요", "다음 영상에서 만나요") | Whisper hallucination over silence | the filter drops most; delete leftovers from `words.json` |
| a real line was dropped | low-confidence speech (mumbling, far mic) | add it back to `words.json` with its times from `whisper/*.json` |
| misspelled names/terms | no hint | re-run `prepare --prompt "<terms>"` or edit `words.json` |
| voice sounds muffled or robotic | denoise too strong for this audio | `prepare --denoise light --no-transcribe`, render again |
| still noisy | heavy wind/traffic/crowd | `--denoise strong`; install DeepFilterNet for best results |
| music under the voice | background music in the recording | `prepare --music` (needs Demucs) |
| other people talking stays | voice-on-voice can't be separated reliably by free tools | tell the user plainly; suggest a closer mic next time |
| picture sideways/upside down | orientation lock while filming | `prepare --rotate ccw` / `cw` / `180` |
| captions over a face or cut off | layout/crop | check with `preview`; change `--crop-x`, `--layout blur`, `--font-size`, `--max-chars` |
| title over a face | subject's head near the top | `--title-pos bottom` (no captions) or no title |
| Windows path or Korean file name errors | quoting or odd characters | quote paths; rename to ASCII letters, digits, `_` |
| music pumps up and down with ambience | ducking reacts to non-speech sound | `--no-duck` |
| output > 3 min refused | platform limit | choose a shorter range |

When a command fails, the script prints the last part of the ffmpeg/Whisper log. Explain the cause in plain words; don't paste the log at the user.
