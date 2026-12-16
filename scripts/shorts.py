#!/usr/bin/env python3
"""shorts-maker: turn a video into a 9:16 short with clean audio, burned-in
word-highlight captions and optional royalty-free background music.

Subcommands
  check     report OS, tools and assets, with install hints
  prepare   inspect + preview frames + denoise + transcribe  (run once per source video)
  render    captions + reframe + music + encode one clip      (run once per short)
  bgm       synthesize a royalty-free music loop
  preview   grab a still from a finished short to check the layout
  pending   list videos in <Shorts>/input that have no short in output/ yet
  add       copy a video from anywhere (Downloads, an attachment) into <Shorts>/input

Only the Python standard library is used, so `uv run --no-project` or any
python3 >= 3.8 works on macOS, Windows and Linux.
"""
import argparse
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
FONTS = SKILL / "assets" / "fonts"
RNN = SKILL / "assets" / "rnnoise"
W, H = 1080, 1920

for s in (sys.stdout, sys.stderr):
    try:
        s.reconfigure(encoding="utf-8")
    except Exception:
        pass


def log(*a):
    print(*a, flush=True)


def die(msg):
    print("ERROR: " + msg, file=sys.stderr, flush=True)
    sys.exit(1)


# ---------------------------------------------------------------- tools

def _has_filter(ff, name):
    try:
        out = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    except OSError:
        return False
    return re.search(r"^\s*\S+\s+%s\s" % re.escape(name), out, re.M) is not None


_FF = None


def ffmpeg():
    """Pick an ffmpeg that can burn ASS subtitles (needs libass)."""
    global _FF
    if _FF:
        return _FF
    cands = [os.environ.get("SHORTS_FFMPEG"),
             "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg",
             "/usr/local/opt/ffmpeg-full/bin/ffmpeg",
             shutil.which("ffmpeg")]
    found = [c for c in cands if c and Path(c).exists()]
    if not found:
        die("ffmpeg not found. Run `check` for install steps.")
    for c in found:
        if _has_filter(c, "ass"):
            _FF = c
            return c
    _FF = found[0]
    return _FF


def ffprobe():
    ff = Path(ffmpeg())
    p = ff.with_name("ffprobe" + (".exe" if ff.suffix.lower() == ".exe" else ""))
    return str(p) if p.exists() else (shutil.which("ffprobe") or die("ffprobe not found"))


def run(cmd, cwd=None, quiet=True):
    cmd = [str(c) for c in cmd]
    r = subprocess.run(cmd, cwd=cwd, capture_output=quiet, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        tail = (r.stderr or "")[-2500:] if quiet else ""
        die("command failed: %s\n%s" % (" ".join(cmd[:6]) + " ...", tail))
    return r


def whisper_backend():
    forced = os.environ.get("SHORTS_WHISPER")  # "mlx" or "ct2"
    if forced in ("mlx", "ct2"):
        return forced if shutil.which("mlx_whisper" if forced == "mlx" else "whisper-ctranslate2") else None
    is_apple = platform.system() == "Darwin" and platform.machine() == "arm64"
    if is_apple and shutil.which("mlx_whisper"):
        return "mlx"
    if shutil.which("whisper-ctranslate2"):
        return "ct2"
    if shutil.which("mlx_whisper"):
        return "mlx"
    return None


# ---------------------------------------------------------------- paths

def layout_for(src, workroot=None):
    """Shorts/input/x.mp4 -> work=Shorts/work/x, out=Shorts/output."""
    src = Path(src).resolve()
    root = Path(workroot).resolve() if workroot else (src.parent.parent if src.parent.name.lower() == "input" else src.parent)
    stem = re.sub(r"[^\w\-]+", "_", src.stem, flags=re.U).strip("_") or "video"
    work = root / "work" / stem
    out = root / "output"
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    return root, work, out, stem


# ---------------------------------------------------------------- check

def cmd_check(a):
    osname = {"Darwin": "mac", "Windows": "win"}.get(platform.system(), "linux")
    info = {"os": osname, "arch": platform.machine(), "python": platform.python_version()}
    ff = None
    try:
        ff = ffmpeg()
    except SystemExit:
        pass
    info["ffmpeg"] = ff
    info["ffmpeg_has_libass"] = bool(ff and _has_filter(ff, "ass"))
    info["ffmpeg_has_arnndn"] = bool(ff and _has_filter(ff, "arnndn"))
    info["whisper"] = whisper_backend()
    info["fonts"] = sorted(p.name for p in FONTS.glob("*.otf"))
    info["rnnoise_models"] = sorted(p.name for p in RNN.glob("*.rnnn"))
    info["deepfilternet"] = bool(shutil.which("deepFilter"))
    info["demucs"] = bool(shutil.which("demucs"))
    log(json.dumps(info, ensure_ascii=False, indent=2))

    hints = []
    if not ff or not info["ffmpeg_has_libass"]:
        hints.append({"mac": "brew install ffmpeg-full   (plain `ffmpeg` formula has no libass)",
                      "win": "winget install --id Gyan.FFmpeg -e   (then open a new PowerShell)",
                      "linux": "sudo apt install -y ffmpeg   (Ubuntu/Debian; other distros: package manager)"}[osname])
    if not info["whisper"]:
        if osname == "mac" and platform.machine() == "arm64":
            hints.append("uv tool install mlx-whisper && uv tool update-shell")
        else:
            hints.append("uv tool install whisper-ctranslate2 && uv tool update-shell")
    if not info["fonts"]:
        hints.append("assets/fonts is empty: captions fall back to a system font")
    if hints:
        log("\nMISSING:")
        for h in hints:
            log("  - " + h)
    else:
        log("\nREADY")


# ---------------------------------------------------------------- prepare

ROT = {"cw": "transpose=1", "ccw": "transpose=2", "180": "hflip,vflip"}


def probe(src, rotate=None):
    r = run([ffprobe(), "-v", "error", "-print_format", "json", "-show_streams", "-show_format", src])
    j = json.loads(r.stdout)
    v = next((s for s in j["streams"] if s.get("codec_type") == "video"), None)
    au = next((s for s in j["streams"] if s.get("codec_type") == "audio"), None)
    if not v:
        die("no video stream in %s" % src)
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    rot = rot or int(float((v.get("tags") or {}).get("rotate", 0)))
    if abs(rot) % 180 == 90:
        w, h = h, w
    if rotate in ("cw", "ccw"):
        w, h = h, w
    dur = float(j["format"].get("duration") or v.get("duration") or 0)
    num, den = (v.get("avg_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den) if float(den or 0) else 30.0
    ratio = w / h
    orient = "portrait" if ratio < 0.8 else "square" if ratio < 1.25 else "landscape"
    return {"width": w, "height": h, "duration": round(dur, 2), "fps": round(fps, 2),
            "has_audio": au is not None, "orientation": orient,
            "suggested_layout": "keep" if orient == "portrait" else "blur"}


def denoise(src_audio, out_wav, level, music):
    """Return path of cleaned 48 kHz mono wav."""
    ff = ffmpeg()
    tmp = Path(out_wav).with_name("_stage.wav")
    run([ff, "-y", "-i", src_audio, "-vn", "-ac", "1", "-ar", "48000", tmp])
    cur = tmp

    if music:
        if shutil.which("demucs"):
            sep = Path(out_wav).parent / "demucs"
            run(["demucs", "--two-stems=vocals", "-n", "htdemucs", "-o", sep, cur])
            voc = next(sep.glob("htdemucs/*/vocals.wav"), None)
            if voc:
                v2 = Path(out_wav).with_name("_vocals.wav")
                run([ff, "-y", "-i", voc, "-ac", "1", "-ar", "48000", v2])
                cur = v2
        else:
            log("WARN: demucs not installed, skipping music separation")

    if level == "strong" and shutil.which("deepFilter"):
        dfo = Path(out_wav).parent / "dfnet"
        dfo.mkdir(exist_ok=True)
        run(["deepFilter", cur, "-o", dfo])
        got = sorted(dfo.glob("*.wav"), key=os.path.getmtime)
        if got:
            cur = got[-1]
            level = "light"  # DeepFilterNet did the heavy lifting; just polish
    elif level == "strong":
        log("WARN: DeepFilterNet not installed, using strongest ffmpeg chain instead")

    have_rnn = _has_filter(ff, "arnndn") and (RNN / "sh.rnnn").exists()
    chains = {
        "off": "highpass=f=60",
        "light": "highpass=f=80," + ("arnndn=m=sh.rnnn:mix=0.7" if have_rnn else "afftdn=nf=-30"),
        "normal": "highpass=f=80," + ("arnndn=m=sh.rnnn," if have_rnn else "") + "afftdn=nf=-25:tn=1",
        "strong": "highpass=f=100," + ("arnndn=m=cb.rnnn,arnndn=m=sh.rnnn," if have_rnn else "") + "afftdn=nf=-20:tn=1,agate=threshold=0.015:ratio=3:attack=5:release=250",
    }
    # cwd = model dir so the filter can use a bare filename (no Windows drive-letter escaping)
    run([ff, "-y", "-i", Path(cur).resolve(), "-af", chains[level], "-ar", "48000", Path(out_wav).resolve()], cwd=RNN)
    for p in (tmp, Path(out_wav).with_name("_vocals.wav")):
        if p.exists():
            p.unlink()
    return out_wav


def transcribe(wav, work, lang, model, prompt):
    be = whisper_backend()
    if not be:
        die("no Whisper found. Run `check`.")
    tdir = work / "whisper"
    tdir.mkdir(exist_ok=True)
    for f in tdir.glob("*.json"):
        f.unlink()
    if be == "mlx":
        cmd = ["mlx_whisper", wav, "--model", model or "mlx-community/whisper-large-v3-turbo",
               "--output-dir", tdir, "--output-format", "json", "--word-timestamps", "True",
               "--condition-on-previous-text", "False"]
        if lang:
            cmd += ["--language", lang]
        if prompt:
            cmd += ["--initial-prompt", prompt]
    else:
        cmd = ["whisper-ctranslate2", wav, "--model", model or "large-v3-turbo",
               "--output_dir", tdir, "--output_format", "json", "--word_timestamps", "True",
               "--vad_filter", "True"]
        if lang:
            cmd += ["--language", lang]
        if prompt:
            cmd += ["--initial_prompt", prompt]
    log("transcribing with %s (first run downloads the model) ..." % be)
    run(cmd, quiet=True)
    js = sorted(tdir.glob("*.json"), key=os.path.getmtime)
    if not js:
        die("whisper produced no json")
    raw = json.loads(js[-1].read_text(encoding="utf-8"))
    words, segs, dropped = [], [], []
    prev_text = None
    for s in raw.get("segments", []):
        text = s["text"].strip()
        probs = [w.get("probability", 1.0) for w in (s.get("words") or [])]
        mean_p = sum(probs) / len(probs) if probs else 1.0
        norm = re.sub(r"[\s.,!?~]", "", text)
        fake = (mean_p < 0.45
                or (any(h in norm for h in HALLUCINATIONS) and mean_p < 0.85)
                or (norm and norm == prev_text and mean_p < 0.85))
        prev_text = norm
        if fake or not norm:
            dropped.append("[%s] %s" % (_ts(s["start"]), text))
            continue
        segs.append({"s": round(s["start"], 2), "e": round(s["end"], 2), "text": s["text"].strip()})
        for wd in s.get("words") or []:
            t = (wd.get("word") or "").strip()
            if t:
                words.append({"w": t, "s": round(wd["start"], 3), "e": round(wd["end"], 3)})
    if dropped:
        log("dropped %d likely-hallucinated segment(s): %s" % (len(dropped), " / ".join(dropped)))
    data = {"backend": be, "language": raw.get("language", lang), "words": words, "segments": segs, "dropped": dropped}
    (work / "words.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = ["[%s-%s] %s" % (_ts(s["s"]), _ts(s["e"]), s["text"]) for s in segs]
    (work / "transcript.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return data


# Phrases Whisper tends to invent over silence or noise (Korean YouTube outros, broadcaster tags).
HALLUCINATIONS = ["시청해주셔서감사합니다", "시청해주셔서고맙습니다", "다음영상에서만나요", "구독과좋아요",
                  "구독좋아요", "좋아요와구독", "MBC뉴스", "KBS뉴스", "SBS뉴스", "자막제공", "자막by",
                  "Thankyouforwatching", "Pleasesubscribe", "감사합니다감사합니다"]


def speech_level(wav):
    """Mean volume (dB) of the cleaned track; below about -45 dB there is no usable voice."""
    r = subprocess.run([ffmpeg(), "-hide_banner", "-nostats", "-i", str(wav), "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"mean_volume:\s*(-?[\d.]+|-inf) dB", r.stderr)
    return -99.0 if not m or m.group(1) == "-inf" else float(m.group(1))


def _ts(t):
    m, s = divmod(max(0.0, t), 60)
    return "%d:%04.1f" % (m, s)


def cmd_prepare(a):
    src = Path(a.input).resolve()
    if not src.exists():
        die("not found: %s" % src)
    root, work, out, stem = layout_for(src, a.root)
    info = probe(src, a.rotate)
    info.update({"source": str(src), "work": str(work), "output": str(out), "stem": stem, "rotate": a.rotate})
    rot = (ROT[a.rotate] + ",") if a.rotate else ""

    fr = work / "frames"
    fr.mkdir(exist_ok=True)
    for i, pct in enumerate((0.1, 0.5, 0.9)):
        run([ffmpeg(), "-y", "-ss", "%.2f" % (info["duration"] * pct), "-i", src, "-frames:v", "1",
             "-vf", rot + "scale=480:-2", fr / ("frame%d.jpg" % (i + 1))])
    info["frames"] = [str(p) for p in sorted(fr.glob("*.jpg"))]

    if info["has_audio"]:
        clean = work / "clean.wav"
        log("cleaning audio (level=%s%s) ..." % (a.denoise, ", music separation" if a.music else ""))
        denoise(src, clean, a.denoise, a.music)
        info["clean_audio"] = str(clean)
        info["speech_db"] = round(speech_level(clean), 1)
        info["speech"] = info["speech_db"] > -45
        if not info["speech"]:
            log("no speech detected (clean track mean %.1f dB): skipping transcription" % info["speech_db"])
            (work / "words.json").write_text(json.dumps({"words": [], "segments": []}), encoding="utf-8")
            (work / "transcript.txt").write_text("(no speech)\n", encoding="utf-8")
            info["words"] = 0
        elif not a.no_transcribe:
            d = transcribe(clean, work, a.lang, a.model, a.prompt)
            info["words"] = len(d["words"])
            info["transcript"] = str(work / "transcript.txt")
    else:
        log("WARN: video has no audio track; captions will be empty unless you add them by hand")
    (work / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    log(json.dumps(info, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------- captions

def _cw(t):
    """Display width in 'Korean character' units."""
    n = 0.0
    for ch in t:
        n += 1.0 if ord(ch) > 0x2E80 else (0.3 if ch == " " else 0.58)
    return n


def chunk_words(words, max_chars, max_lines=2, max_gap=0.6, max_dur=3.2):
    chunks, cur, lines = [], [], [[]]
    for i, w in enumerate(words):
        if cur:
            prev = cur[-1]
            gap = w["s"] - prev["e"]
            long_ = w["e"] - cur[0]["s"] > max_dur
            punct = re.search(r"[.?!。？！]$", prev["w"]) is not None
            if gap > max_gap or long_ or punct:
                chunks.append((cur, lines))
                cur, lines = [], [[]]
        line_txt = " ".join(x["w"] for x in lines[-1] + [w])
        if lines[-1] and _cw(line_txt) > max_chars:
            if len(lines) >= max_lines:
                chunks.append((cur, lines))
                cur, lines = [], [[]]
            else:
                lines.append([])
        lines[-1].append(w)
        cur.append(w)
    if cur:
        chunks.append((cur, lines))
    return chunks


def _ass_time(t):
    t = max(0.0, t)
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return "%d:%02d:%02d.%02d" % (h, m, s, cs)


def _ass_color(hexrgb, alpha=0):
    h = hexrgb.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return "&H%02X%s%s%s" % (alpha, b, g, r)


def _esc(t):
    return t.replace("\\", "＼").replace("{", "(").replace("}", ")")


def build_ass(words, start, end, title, color, font_size, max_chars, highlight, font, title_pos="top"):
    sel = []
    for w in words:
        if w["e"] <= start or w["s"] >= end:
            continue
        sel.append({"w": _esc(w["w"]), "s": max(0.0, w["s"] - start), "e": min(end, w["e"]) - start})
    dur = end - start
    hi = _ass_color(color)
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,{ol},2,2,90,170,600,1
Style: Title,{font},{tfs},&H00FFFFFF,&H00FFFFFF,&H00111111,&H00111111,-1,0,0,0,100,100,0,0,3,16,0,8,90,170,250,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""".format(W=W, H=H, font=font, fs=font_size, ol=max(4, font_size // 12), tfs=int(font_size * 1.05))
    ev = []
    if title:
        lines_t = re.split(r"\\[nN]|\n|\|", title)
        pos = "{\\an2}" if title_pos == "bottom" else ""
        mv = "600" if title_pos == "bottom" else "0"
        ev.append("Dialogue: 1,%s,%s,Title,,0,0,%s,,%s%s" % (_ass_time(0), _ass_time(dur), mv, pos, "\\N".join(_esc(x.strip()) for x in lines_t)))
    chunks = chunk_words(sel, max_chars)
    srt = []
    for ci, (cw, lines) in enumerate(chunks):
        nxt = chunks[ci + 1][0][0]["s"] if ci + 1 < len(chunks) else dur
        c_end = min(cw[-1]["e"] + 0.35, nxt, dur)
        srt.append((cw[0]["s"], c_end, "\n".join(" ".join(x["w"] for x in ln) for ln in lines)))
        if not highlight:
            txt = "\\N".join(" ".join(x["w"] for x in ln) for ln in lines)
            ev.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,%s" % (_ass_time(cw[0]["s"]), _ass_time(c_end), txt))
            continue
        for i, w in enumerate(cw):
            s = cw[0]["s"] if i == 0 else w["s"]
            e = cw[i + 1]["s"] if i + 1 < len(cw) else c_end
            if e - s < 0.02:
                continue
            parts = []
            for ln in lines:
                parts.append(" ".join(("{\\c%s&}%s{\\c&H00FFFFFF&}" % (hi, x["w"])) if x is w else x["w"] for x in ln))
            ev.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,%s" % (_ass_time(s), _ass_time(e), "\\N".join(parts)))
    return head + "\n".join(ev) + "\n", srt


def write_srt(path, items):
    def t(x):
        ms = int(round(x * 1000))
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return "%02d:%02d:%02d,%03d" % (h, m, s, ms)
    out = []
    for i, (s, e, txt) in enumerate(items, 1):
        out.append("%d\n%s --> %s\n%s\n" % (i, t(s), t(e), txt))
    Path(path).write_text("\n".join(out), encoding="utf-8")


def pick_font(clipdir):
    fdir = clipdir / "fonts"
    fdir.mkdir(exist_ok=True)
    fonts = list(FONTS.glob("*.otf")) + list(FONTS.glob("*.ttf"))
    for f in fonts:
        dst = fdir / f.name
        if not dst.exists():
            shutil.copy2(f, dst)
    if any(f.name.startswith("Pretendard-ExtraBold") for f in fonts):
        return "Pretendard ExtraBold"
    if fonts:
        return "Pretendard"
    sysname = platform.system()
    return {"Darwin": "Apple SD Gothic Neo", "Windows": "Malgun Gothic"}.get(sysname, "Noto Sans CJK KR")


# ---------------------------------------------------------------- bgm

def make_bgm(mood, seed, path):
    sys.path.insert(0, str(HERE))
    import bgm_synth
    samples, secs = bgm_synth.render(mood, seed)
    bgm_synth.write_wav(path, samples)
    return path


def cmd_bgm(a):
    p = Path(a.out).resolve()
    p.parent.mkdir(parents=True, exist_ok=True)
    make_bgm(a.mood, a.seed, p)
    log(str(p))


# ---------------------------------------------------------------- render

def vf_for(layout, crop_x):
    base = "fps=30,"
    if layout == "keep":
        return base + "scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1" % (W, H, W, H)
    if layout == "crop":
        return base + "scale=-2:%d,crop=%d:%d:(iw-%d)*%.3f:0,setsar=1" % (H, W, H, W, crop_x)
    if layout == "screen":
        return base + "scale=%d:-2,pad=%d:%d:0:'min((oh-ih)/2,460)':color=0x111318,setsar=1" % (W, W, H)
    # blur
    return (base + "split=2[bg][fg];[bg]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
            "boxblur=luma_radius=40:luma_power=2,eq=brightness=-0.08[bgb];[fg]scale=%d:-2[fgs];"
            "[bgb][fgs]overlay=0:(H-h)/2,setsar=1" % (W, H, W, H, W))


def cmd_render(a):
    src = Path(a.input).resolve()
    root, work, out, stem = layout_for(src, a.root)
    infof = work / "info.json"
    if not infof.exists():
        die("run `prepare` on this video first")
    info = json.loads(infof.read_text(encoding="utf-8"))
    start = float(a.start or 0)
    end = float(a.end) if a.end else info["duration"]
    end = min(end, info["duration"])
    if end - start <= 0.5:
        die("clip too short: %.2f-%.2f" % (start, end))
    if end - start > 180:
        die("clip is %.0fs; Reels/Shorts max is 180s" % (end - start))
    idx = a.index or 1
    clip = work / ("clip%d" % idx)
    clip.mkdir(exist_ok=True)
    layout = a.layout if a.layout != "auto" else info.get("suggested_layout", "blur")
    if info["orientation"] == "portrait" and layout in ("crop", "screen", "blur"):
        layout = "keep"

    font = pick_font(clip)
    wordsf = work / "words.json"
    words = json.loads(wordsf.read_text(encoding="utf-8"))["words"] if wordsf.exists() and not a.no_captions else []
    if a.title_pos == "bottom" and words and not a.no_captions:
        log("WARN: --title-pos bottom shares the caption area; captions may overlap the title")
    ass, srt = build_ass(words, start, end, a.title, a.color, a.font_size, a.max_chars, not a.no_highlight, font, a.title_pos)
    (clip / "captions.ass").write_text(ass, encoding="utf-8")

    name = "%s_short%d" % (stem, idx)
    mp4 = out / (name + ".mp4")
    write_srt(out / (name + ".srt"), srt)

    ff = ffmpeg()
    if not _has_filter(ff, "ass"):
        die("this ffmpeg has no libass, so captions cannot be burned in. Run `check` for the fix.")
    dur = end - start
    cmd = [ff, "-y", "-ss", "%.3f" % start, "-to", "%.3f" % end, "-i", src]
    use_raw = a.orig_audio == "raw" and info.get("has_audio")
    has_voice = a.orig_volume > -60 and (use_raw or (bool(info.get("clean_audio")) and Path(info["clean_audio"]).exists()))
    if has_voice and not use_raw:
        cmd += ["-ss", "%.3f" % start, "-to", "%.3f" % end, "-i", info["clean_audio"]]

    bgm = None
    if a.bgm and a.bgm != "none":
        if a.bgm.startswith("gen:"):
            bgm = clip / ("bgm_%s.wav" % a.bgm[4:])
            log("generating %s background music ..." % a.bgm[4:])
            make_bgm(a.bgm[4:], a.seed, bgm)
        else:
            bgm = Path(a.bgm).resolve()
            if not bgm.exists():
                die("bgm not found: %s" % bgm)
        cmd += ["-stream_loop", "-1", "-i", bgm]

    rot = (ROT[info["rotate"]] + ",") if info.get("rotate") else ""
    vf = "[0:v]" + rot + vf_for(layout, a.crop_x) + ",ass=captions.ass:fontsdir=fonts[v]"
    af = []
    if use_raw:
        vi, bi = 0, 1
    else:
        vi, bi = (1, 2) if has_voice else (None, 1)
    fade_out = max(0.0, dur - 1.5)
    if bgm:
        af.append("[%d:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:%.3f,asetpts=N/SR/TB,volume=%sdB,"
                  "afade=t=in:d=1,afade=t=out:st=%.3f:d=1.5[m]" % (bi, dur, a.bgm_volume, fade_out))
    if has_voice:
        af.append("[%d:a]aformat=sample_rates=48000:channel_layouts=stereo,asetpts=N/SR/TB,volume=%sdB[vo]" % (vi, a.orig_volume))
        if bgm and a.no_duck:
            af.append("[vo][m]amix=inputs=2:normalize=0:duration=first[mx]")
            src_a = "[mx]"
        elif bgm:
            af.append("[vo]asplit=2[v1][v2]")
            af.append("[m][v2]sidechaincompress=threshold=0.02:ratio=12:attack=15:release=400[md]")
            af.append("[v1][md]amix=inputs=2:normalize=0:duration=first[mx]")
            src_a = "[mx]"
        else:
            src_a = "[vo]"
    else:
        src_a = "[m]" if bgm else None
    if src_a:
        af.append("%sloudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]" % src_a)

    fc = ";".join([vf] + af)
    cmd += ["-filter_complex", fc, "-map", "[v]"]
    if src_a:
        cmd += ["-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    cmd += ["-t", "%.3f" % dur, "-c:v", "libx264", "-preset", a.preset, "-crf", "20", "-profile:v", "high",
            "-pix_fmt", "yuv420p", "-r", "30", "-movflags", "+faststart", mp4]
    log("rendering %s (%s, %.1fs) ..." % (mp4.name, layout, dur))
    run(cmd, cwd=clip)
    res = {"video": str(mp4), "srt": str(out / (name + ".srt")), "caption_txt": str(out / (name + "_caption.txt")),
           "layout": layout, "seconds": round(dur, 2), "bgm": str(bgm) if bgm else None, "ass": str(clip / "captions.ass")}
    log(json.dumps(res, ensure_ascii=False, indent=1))


def cmd_preview(a):
    v = Path(a.video).resolve()
    o = Path(a.out).resolve() if a.out else v.with_suffix(".preview.jpg")
    t = a.at
    if t is None:
        r = run([ffprobe(), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", v])
        t = float(r.stdout.strip() or 2) * 0.4
    run([ffmpeg(), "-y", "-ss", "%.2f" % t, "-i", v, "-frames:v", "1", "-vf", "scale=540:-2", o])
    log(str(o))


VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mts", ".3gp"}


def default_root():
    """The Shorts folder: $SHORTS_ROOT, the current folder if it looks like one, else ~/Shorts."""
    env = os.environ.get("SHORTS_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    cwd = Path.cwd()
    if (cwd / "input").is_dir() or cwd.name.lower() == "shorts":
        return cwd
    return Path.home() / "Shorts"


def cmd_add(a):
    root = Path(a.root).expanduser().resolve() if a.root else default_root()
    inp = root / "input"
    inp.mkdir(parents=True, exist_ok=True)
    (root / "output").mkdir(exist_ok=True)
    added = []
    for v in a.videos:
        src = Path(v.strip().strip('"').strip("'")).expanduser().resolve()
        if not src.is_file():
            die("not found: %s" % src)
        if src.parent == inp:
            added.append(str(src))
            continue
        dst = inp / src.name
        n = 2
        while dst.exists():
            if dst.stat().st_size == src.stat().st_size:
                break  # same file already copied
            dst = inp / ("%s_%d%s" % (src.stem, n, src.suffix))
            n += 1
        if not dst.exists():
            log("copying %s -> %s" % (src.name, dst))
            shutil.copy2(src, dst)
        added.append(str(dst))
    log(json.dumps({"root": str(root), "videos": added}, ensure_ascii=False, indent=1))


def cmd_pending(a):
    root = Path(a.root).resolve()
    inp = root / "input" if (root / "input").is_dir() else root
    out = root / "output"
    todo = []
    for f in sorted(inp.iterdir()):
        if f.is_file() and f.suffix.lower() in VIDEO_EXT and not f.name.startswith("."):
            stem = re.sub(r"[^\w\-]+", "_", f.stem, flags=re.U).strip("_") or "video"
            if a.all or not list(out.glob("%s_short*.mp4" % stem)):
                todo.append(str(f))
    log(json.dumps({"input": str(inp), "pending": todo}, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------- cli

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)

    sp.add_parser("check")

    q = sp.add_parser("prepare")
    q.add_argument("input")
    q.add_argument("--root", help="Shorts folder (default: parent of input/)")
    q.add_argument("--denoise", choices=["off", "light", "normal", "strong"], default="normal")
    q.add_argument("--music", action="store_true", help="separate voice from background music (demucs)")
    q.add_argument("--lang", default="ko")
    q.add_argument("--model")
    q.add_argument("--prompt", help="proper nouns / spelling hints for Whisper")
    q.add_argument("--no-transcribe", action="store_true")
    q.add_argument("--rotate", choices=["cw", "ccw", "180"], help="fix a sideways/upside-down picture")

    r = sp.add_parser("render")
    r.add_argument("input")
    r.add_argument("--root")
    r.add_argument("--start", type=float)
    r.add_argument("--end", type=float)
    r.add_argument("--index", type=int, help="short number, used in the file name")
    r.add_argument("--layout", choices=["auto", "keep", "crop", "screen", "blur"], default="auto")
    r.add_argument("--crop-x", type=float, default=0.5, help="crop centre 0=left .5=middle 1=right")
    r.add_argument("--title")
    r.add_argument("--title-pos", choices=["top", "bottom"], default="top",
                   help="bottom: put the title where captions go (use when a face is at the top and there are no captions)")
    r.add_argument("--color", default="#FFD400", help="highlight colour")
    r.add_argument("--font-size", type=int, default=76)
    r.add_argument("--max-chars", type=float, default=11, help="max Korean chars per caption line")
    r.add_argument("--no-highlight", action="store_true")
    r.add_argument("--no-captions", action="store_true")
    r.add_argument("--bgm", help="audio file, gen:calm|gen:bright|gen:lofi, or none")
    r.add_argument("--bgm-volume", type=float, default=-20, help="music level in dB before ducking")
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--orig-audio", choices=["clean", "raw"], default="clean",
                   help="clean = denoised voice track, raw = the video's own sound (ambience, impacts)")
    r.add_argument("--orig-volume", type=float, default=0, help="dB for the original/voice track; -99 mutes it")
    r.add_argument("--no-duck", action="store_true", help="don't lower the music under the original track")
    r.add_argument("--preset", default="medium")

    b = sp.add_parser("bgm")
    b.add_argument("--mood", choices=["calm", "bright", "lofi"], default="lofi")
    b.add_argument("--seed", type=int, default=0)
    b.add_argument("--out", required=True)

    v = sp.add_parser("preview")
    v.add_argument("video")
    v.add_argument("--at", type=float)
    v.add_argument("--out")

    ad = sp.add_parser("add")
    ad.add_argument("videos", nargs="+")
    ad.add_argument("--root", help="Shorts folder (default: $SHORTS_ROOT, the current folder if it has input/, else ~/Shorts)")

    pe = sp.add_parser("pending")
    pe.add_argument("root", help="the Shorts folder")
    pe.add_argument("--all", action="store_true", help="list every video, even ones already made")

    a = p.parse_args()
    {"check": cmd_check, "prepare": cmd_prepare, "render": cmd_render, "bgm": cmd_bgm, "preview": cmd_preview, "pending": cmd_pending, "add": cmd_add}[a.cmd](a)


if __name__ == "__main__":
    main()
