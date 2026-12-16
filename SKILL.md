---
name: shorts-maker
description: Turn the user's own videos (long talks or vlogs, screen recordings and app demos, vertical phone clips) into upload-ready 9:16 shorts for Instagram Reels, YouTube Shorts and TikTok, using only free local tools on macOS, Windows or Linux. Removes background noise, transcribes speech with Whisper, burns in big word-by-word highlighted captions, reframes to 1080x1920, adds royalty-free background music with automatic ducking, and writes the post caption with hashtags. Use this whenever the user wants a short, reel, 쇼츠, 릴스, 숏폼, 세로 영상, or asks to add subtitles/자막, remove noise/소음 제거, add background music/배경음악 to a clip, cut highlights from a long video, or make a video ready to post, even if they only drop a video file with no instructions, or say 알아서/자동으로/그냥 만들어줘 (auto mode: no questions, finished files at the end).
---

# Shorts maker

Everything runs on the user's computer with free tools: ffmpeg (cut, reframe, denoise, encode), Whisper (mlx-whisper on Apple Silicon, faster-whisper elsewhere) and a bundled music synthesizer. Video and audio never leave the machine; only the transcript text is read by you. Reply in the user's language (usually Korean, friendly 해요체) and keep tool chatter out of the reply: the user cares about the finished short, not the commands.

All work goes through one script. `SKILL_DIR` below is the folder that holds this file.

```
uv run --no-project python "SKILL_DIR/scripts/shorts.py" <subcommand> ...
```

If `uv` is missing, `python3` (macOS/Linux) or `py` (Windows) works too: the script uses only the standard library. Quote every path; Windows paths and Korean file names are fine when quoted.

## Folders and getting the video

The user keeps a `Shorts` folder: `input/` for sources, `output/` for finished shorts, `bgm/` (optional) for music they downloaded. The script creates `work/<name>/` for intermediate files (clean audio, transcript, frames, per-clip captions) and reuses it, so a re-render never repeats denoising or transcription.

Most users work in the Claude desktop app, not a terminal, and hand you the video by dragging it into the message box. It arrives as a file mention with a full path, often outside the Shorts folder (for example `@"/Users/me/Downloads/IMG_2019.mp4"` or `@"C:\Users\me\Videos\clip.mov"`). Others type `@input/...` or just describe it ("the cafe video"). Whatever the form:

1. Find the file. If it's only described, look in `input/`, then Downloads, Desktop, Movies/Videos, newest first, and confirm the name in your reply.
2. If it isn't already in `<Shorts>/input/`, run `shorts.py add "<path>"`. It copies the video into `input/` (the original stays where it was), never overwrites, and prints the new path. Work only on that copy.
3. The Shorts folder is the session's working folder when it has `input/` or is named Shorts; otherwise `~/Shorts` (created if missing). Set `SHORTS_ROOT` or pass `--root` to use another.

Video processing runs on the user's own computer. If you can't run commands there (a plain chat with no terminal or file access), say that this skill needs the desktop app's Code tab or Claude Code in a terminal, and stop.

## Auto mode (영상만 넣고 알아서)

Use auto mode when the user gives a video with no other instructions, or says 알아서, 자동으로, 그냥 만들어줘, 다 맡길게, or asks for every new video in `input/`. The user wants finished files, not a conversation: run the whole workflow below without stopping, make every choice yourself with the defaults here, and explain the choices once at the end so they can ask for changes.

The only reasons to stop and ask are things you can't do safely on your own: installing missing tools (step 1; ask once, then continue), or a video you can't make sense of at all.

| Decision | Auto default |
|---|---|
| Which videos | The one given (after `add`). For "input 폴더 전부/새 영상": run `shorts.py pending "<Shorts>"` and do every video it lists, one after another |
| Rotation | Look at the frames; if people or text are sideways or upside down, re-run `prepare --rotate ...` |
| Noise | `--denoise normal`; `strong` if the transcript or frames suggest outdoors, wind, traffic, crowds; `--music` only if Demucs is installed and music is clearly under the voice |
| Name hints | Take `--prompt` terms from the file name and folder; after transcription, fix obvious misrecognitions in `words.json` using context |
| Clip | Up to 60 s: the whole video, dead air trimmed. Longer: the single best 15–45 s moment (strong opening line, complete thought). If the user asked for several (“3개”), the best N that don't overlap |
| Layout | Portrait → `keep`; screen recording → `screen`; one person/subject → `crop` with `--crop-x` from the frames; otherwise `blur` |
| Title | Screen recordings: always, from what's shown or said. Speech clips: only when the hook isn't already in the first caption. No speech: a short, plain title based only on what is unmistakably visible (“오늘의 운동 기록”, “카페 브이로그”), never specifics you can't see (exercise names, places, products); `--title-pos bottom` if a head is near the top |
| Music | Speech: `gen:lofi` or `gen:calm` at `--bgm-volume -24` (ducks under the voice). No speech: `gen:bright` for action and sport, `gen:calm` for scenery, `gen:lofi` for daily life, at `-12` with `--orig-audio raw --orig-volume -10 --no-duck`. A track in `Shorts/bgm/` wins over generated music. If `Shorts/shorts-style.json` exists, its settings win over all of these |
| Check | Always run step 7 on your own output and fix what's wrong before reporting |
| Caption | Always write `_caption.txt` |

Report at the end in a few lines per video: the files, the clip range and why you picked it, layout, title, music, any rotation or text corrections, and one line inviting changes (“음악 빼줘”, “다른 구간으로”, “제목 바꿔줘”). For long videos, also list two runner-up moments with their times so the user can ask for them.

## Workflow

### 1. Check the setup (first use, or after any tool error)

Run `check`. It prints JSON and ends with `READY` or a `MISSING` list with the exact install command for this OS. Install what's missing, asking first, using `references/setup.md`. Common trap on macOS: Homebrew's plain `ffmpeg` has no libass, so captions can't be burned; `ffmpeg-full` is needed, and the script finds it automatically.

### 2. Prepare the source once

```
shorts.py prepare "<video>" --denoise normal --prompt "<names and terms>"
```

- `--denoise`: pick from what the user says. `normal` by default. `strong` for wind, traffic, crowds, loud fans (uses DeepFilterNet if installed, otherwise a heavier ffmpeg chain with a gate). `light` if the voice sounds thin after `normal`, or for a quiet room. `off` for studio audio.
- `--music`: the clip has shop or background music under the voice (needs Demucs; offer to install it if missing).
- `--prompt`: always pass proper nouns, brand names, product names, places and jargon the user mentioned or that appear in the file name. Whisper misspells these without a hint (in testing, "한영 전환" came out as "환영 전환" without one).
- `--rotate cw|ccw|180`: phone clips are often sideways even when the file's own rotation flag says otherwise (filmed with orientation lock on). If the frames show people or text on their side or upside down, re-run `prepare` with the rotation that makes them upright. `ccw` turns the picture 90° counter-clockwise. The setting is saved and applied to every render of that video.
- `--model`: leave the default (large-v3-turbo). On a slow CPU-only machine, `small` or `medium` is faster at some accuracy cost; offer it if transcription takes too long.

It prints `info.json` (size, length, orientation, suggested layout, frame paths, `speech`) and writes `transcript.txt` and `words.json`.

Whisper invents text over silence and noise ("안녕하세요", "다음 영상에서 만나요", "시청해주셔서 감사합니다"). The script guards against this three ways: it skips transcription when the cleaned track is near-silent (`"speech": false`), drops segments with low word confidence, and drops known outro phrases. Dropped lines are printed; if one was real, add it back to `words.json` by hand.

### 3. Look and read before cutting

- Open the three frames in `work/<name>/frames/` with the Read tool to see what the video is. Choose the layout:
  - `keep`: already vertical. The script forces this for portrait sources.
  - `crop`: one person or one subject filling a landscape frame. Set `--crop-x` (0 = left edge, 0.5 = centre, 1 = right edge) to where the subject is in the frames.
  - `screen`: screen recordings and app demos. The full screen stays visible in the upper middle, with a title band above and captions below. Always give a short `--title`.
  - `blur`: landscape footage where cropping would lose something (several people, wide scenes). The full frame sits over a blurred copy of itself.
- Proofread `transcript.txt`. Fix misheard words by editing the `"w"` values in `words.json` (keep `s`/`e` timings, keep one word per entry). Adding `.`, `?` or `!` at sentence ends gives cleaner caption breaks. Mention the corrections you made in one line.

When `"speech": false` (workouts, cooking, scenery, B-roll), there are no captions. Make the short from the picture: a title, music, and usually the video's own sound kept low for atmosphere (`--orig-audio raw --orig-volume -10 --no-duck`; the denoised track would be silent). Ask the user what the clip is about if a title isn't obvious from the frames, and don't guess specifics such as exercise names.

### 4. Choose the clip

- Source longer than about 60 s, or the user asks for highlights: propose 3 to 5 candidates of 15 to 45 s each from `transcript.txt`. For each, give the start–end time, the opening line (the hook), why it works on its own, and a suggested title. Start on a strong line (question, surprising claim, payoff), never mid-sentence; end after a complete thought. Then stop and let the user pick.
- Shorter source: use the whole thing, trimming dead air at the start and end (start ≈ 0.2 s before the first word, end ≈ 0.5 s after the last).
- Hard limits: Reels/Shorts max 180 s; the sweet spot is 15–45 s.

### 5. Render

```
shorts.py render "<video>" --index 1 --start 12.4 --end 41.0 --layout screen --title "첫 줄|둘째 줄" [--bgm ...]
```

- `--index` numbers the outputs: `output/<name>_short<index>.mp4` and `.srt`.
- Title: `|` breaks the line. Keep each line under about 10 Korean characters. `--title-pos top` (default) sits near the top; if a face or the subject's head is in the top quarter of the frames, use `--title-pos bottom` when there are no captions, or drop the title.
- Original sound: `--orig-audio clean` (default, denoised voice) or `raw` (the video's own sound, for ambience); `--orig-volume` in dB (`-99` mutes it).
- Caption style: `--color "#FFD400"` (highlight), `--font-size 76`, `--max-chars 11` (Korean characters per line), `--no-highlight` (plain captions), `--no-captions`.
- Rendering takes seconds to a minute; it doesn't re-transcribe, so fixes are cheap.

### 6. Background music (free)

Add music when the user asks for it, or when the clip has no speech. Otherwise don't, but mention in one line that you can add it.

- **User's own tracks**: if `Shorts/bgm/` has audio files, prefer them; choose by file name and mood, or ask if there are several. `--bgm "<Shorts>/bgm/track.mp3"`.
- **Generated**: `--bgm gen:calm` (soft pads, no drums), `gen:bright` (upbeat pop), `gen:lofi` (lo-fi beat, warm, vinyl crackle). Synthesized from scratch, so no one owns it and it's safe anywhere. `--seed N` gives a different variation (key and melody).
- `--bgm-volume` (dB, default -20) sets the music level. Music ducks automatically while someone speaks and fades in and out. Use -12 to -14 for clips with no speech (plus `--no-duck` when the original sound is ambience, so clanks and footsteps don't pump the music), -24 if the user says the music is too loud.
- For licensing and where to find free tracks, read `references/music.md` when the user asks or brings a track of unclear origin. Never use a commercial song the user doesn't have rights to; suggest Instagram's in-app music for that instead.

### 7. Check the result

Run `shorts.py preview "<output mp4>" --at <seconds>` at two moments where a caption is on screen, and look at the stills. Check that captions are whole, readable, not over a face or key UI, and that the title isn't clipped. If something is off, adjust (`--crop-x`, `--font-size`, `--max-chars`, layout) and render again.

### 8. Write the post caption

Write `output/<name>_short<index>_caption.txt` yourself: a hook first line (question or bold claim), one or two short lines, then 3 to 5 relevant hashtags. Match the user's tone and language.

### 9. Report

Tell the user, briefly: which files were made (full paths), length, layout, what was cleaned or corrected, and whether music was added. Point out the one thing worth checking by ear or eye, if any. Upload steps (move to phone → Instagram + → Reel → pick the video → don't add Instagram's auto-captions → paste caption) only if they seem new to it.

## Follow-up requests

| User says | Do |
|---|---|
| the picture is sideways | `prepare --rotate ccw` (or `cw`, `180`) `--no-transcribe`, then render |
| fix a word in the captions | edit `words.json`, `render` again with the same arguments |
| bigger/smaller text, other colour | `--font-size`, `--color`, render again |
| voice sounds muffled / still noisy | `prepare --denoise light` (or `strong`) `--no-transcribe`, then render |
| add / change / remove music | `--bgm ...` or `--bgm none`, render again |
| keep this style from now on | save the flags to `Shorts/shorts-style.json` and read that file before every future render |
| make all videos in input/ | `shorts.py pending "<Shorts>"` lists the ones without output yet; in auto mode, make them all; otherwise render short ones directly and for ones over 60 s collect candidates for all of them and ask once |

## When something fails

Read `references/troubleshooting.md`. Show the user the plain-language cause, not the raw ffmpeg log. For platform sizes and safe areas, see `references/platforms.md`.
