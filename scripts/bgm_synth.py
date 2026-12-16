"""Royalty-free background music synthesizer (pure Python stdlib).

Every sound here is generated from sine waves and noise, so the result has no
copyright owner and can be used anywhere. It renders a seamless loop; the
renderer loops it to the clip length with ffmpeg.
"""
import math
import random
import struct
import wave
from array import array

SR = 32000

MOODS = {
    # bpm, chords (midi notes), arp on, drums style, lowpass (0..1, lower = darker), crackle
    "calm": dict(bpm=72, chords=[[48, 55, 59, 64], [45, 52, 55, 60], [41, 48, 52, 57], [43, 50, 55, 59]],
                 arp="sparse", drums=None, lp=0.35, crackle=0.0),
    "bright": dict(bpm=104, chords=[[48, 55, 60, 64], [43, 55, 59, 62], [45, 52, 57, 60], [41, 53, 57, 60]],
                   arp="eighths", drums="pop", lp=0.55, crackle=0.0),
    "lofi": dict(bpm=78, chords=[[50, 57, 60, 64, 65], [43, 53, 57, 59, 64], [48, 55, 59, 62, 64], [45, 55, 58, 61]],
                 arp="sparse", drums="boombap", lp=0.22, crackle=0.004),
}


def _freq(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


class Loop:
    def __init__(self, seconds):
        self.n = int(seconds * SR)
        self.buf = array("f", [0.0]) * self.n

    def add(self, start, samples):
        n = self.n
        i0 = int(start * SR)
        buf = self.buf
        for k, v in enumerate(samples):
            buf[(i0 + k) % n] += v  # wrap tails so the loop is seamless


def _pad(freq, dur, amp, detune=0.004, vibrato=0.0):
    n = int(dur * SR)
    att, rel = 0.35 * SR, 0.9 * SR
    out = []
    f1, f2 = freq * (1 - detune), freq * (1 + detune)
    p1 = p2 = 0.0
    for i in range(n + int(rel)):
        env = min(1.0, i / att) if i < n else max(0.0, 1 - (i - n) / rel)
        vib = 1 + vibrato * math.sin(2 * math.pi * 0.6 * i / SR)
        p1 += 2 * math.pi * f1 * vib / SR
        p2 += 2 * math.pi * f2 * vib / SR
        out.append(amp * env * (math.sin(p1) + math.sin(p2)) * 0.5)
    return out


def _pluck(freq, amp, decay=0.5):
    n = int(decay * 2.2 * SR)
    out = []
    for i in range(n):
        t = i / SR
        env = math.exp(-t / (decay * 0.45)) * min(1.0, i / 60)
        ph = 2 * math.pi * freq * t
        out.append(amp * env * (math.sin(ph) + 0.25 * math.sin(3 * ph) + 0.1 * math.sin(5 * ph)))
    return out


def _bass(freq, dur, amp):
    n = int(dur * SR)
    out = []
    for i in range(n):
        t = i / SR
        env = min(1.0, i / 200) * (1 - i / n) ** 0.6
        out.append(amp * env * math.sin(2 * math.pi * freq * t))
    return out


def _kick(amp):
    n = int(0.4 * SR)
    out, ph = [], 0.0
    for i in range(n):
        t = i / SR
        f = 45 + 70 * math.exp(-t / 0.03)
        ph += 2 * math.pi * f / SR
        out.append(amp * math.exp(-t / 0.12) * math.sin(ph))
    return out


def _snare(rng, amp):
    n = int(0.25 * SR)
    return [amp * (0.7 * math.exp(-(i / SR) / 0.07) * rng.uniform(-1, 1)
                   + 0.5 * math.exp(-(i / SR) / 0.04) * math.sin(2 * math.pi * 190 * i / SR)) for i in range(n)]


def _hat(rng, amp):
    n = int(0.06 * SR)
    out, prev = [], 0.0
    for i in range(n):
        x = rng.uniform(-1, 1)
        out.append(amp * math.exp(-(i / SR) / 0.015) * (x - prev))  # crude high-pass
        prev = x
    return out


def render(mood="lofi", seed=0):
    """Return (samples, seconds) of a seamless 8-bar loop."""
    cfg = MOODS[mood]
    rng = random.Random(seed)
    beat = 60.0 / cfg["bpm"]
    bar = 4 * beat
    chords = cfg["chords"]
    bars = 8
    loop = Loop(bars * bar)
    transpose = rng.choice([0, 0, 2, -3, 5])

    for b in range(bars):
        ch = [m + transpose for m in chords[b % len(chords)]]
        t0 = b * bar
        for m in ch:
            loop.add(t0, _pad(_freq(m + 12), bar * 0.95, 0.06, vibrato=0.002 if mood == "lofi" else 0.0))
        root = _freq(ch[0] - 12)
        loop.add(t0, _bass(root, beat * 1.8, 0.22))
        loop.add(t0 + 2 * beat, _bass(root, beat * 1.8, 0.18))
        tones = sorted(ch)[1:] + [ch[1] + 12]
        if cfg["arp"] == "eighths":
            for k in range(8):
                loop.add(t0 + k * beat / 2, _pluck(_freq(tones[k % len(tones)] + 12), 0.07, 0.35))
        elif cfg["arp"] == "sparse":
            for k in rng.sample(range(8), 3):
                loop.add(t0 + k * beat / 2, _pluck(_freq(rng.choice(tones) + 12), 0.06, 0.6))
        if cfg["drums"] == "pop":
            for k in range(4):
                if k in (0, 2):
                    loop.add(t0 + k * beat, _kick(0.5))
                else:
                    loop.add(t0 + k * beat, _snare(rng, 0.18))
                loop.add(t0 + k * beat + beat / 2, _hat(rng, 0.12))
        elif cfg["drums"] == "boombap":
            loop.add(t0, _kick(0.55))
            loop.add(t0 + 2.5 * beat, _kick(0.45))
            loop.add(t0 + beat, _snare(rng, 0.2))
            loop.add(t0 + 3 * beat, _snare(rng, 0.2))
            for k in range(8):
                swing = 0.12 * beat if k % 2 else 0.0
                loop.add(t0 + k * beat / 2 + swing, _hat(rng, 0.08 if k % 2 else 0.11))

    buf = loop.buf
    # one-pole low-pass for warmth, run twice around the loop so the start is settled
    a = cfg["lp"]
    y = 0.0
    for _ in range(2):
        for i in range(loop.n):
            y += a * (buf[i] - y)
            buf[i] = y
    if cfg["crackle"]:
        for i in range(loop.n):
            if rng.random() < cfg["crackle"]:
                buf[i] += rng.uniform(-0.25, 0.25)
    peak = max(1e-9, max(abs(v) for v in buf))
    g = 0.5 / peak  # about -6 dBFS
    for i in range(loop.n):
        buf[i] *= g
    return buf, loop.n / SR


def write_wav(path, samples):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767)) for v in samples))
