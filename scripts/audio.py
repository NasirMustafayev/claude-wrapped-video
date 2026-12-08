#!/usr/bin/env python3
"""Music and sound for the Wrapped video. numpy only; ffmpeg decodes and encodes.

    python audio.py analyze <track>                       tempo, first beat and drop of a music file (JSON)
    python audio.py make <out.wav> --bpm 124 --bars 31 --drop 15 [--seed 1]
                                                          original techno track: build, a silent bar, drop on bar `drop`
    python audio.py mix <video.mp4> <music.wav|track> <events.json> <out.mp4>
                                                          music + whooshes/pops/ticks, muxed onto the video

events.json: {"music_start": 0.0, "whoosh": [t...], "pop": [t...], "tick": [t...], "hit": [t...]}
"""
import json, subprocess, sys
import numpy as np

SR = 44100
rng = np.random.default_rng(7)


def decode(path, sr=SR, mono=False):
    ch = 1 if mono else 2
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", str(ch), "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    y = np.frombuffer(raw, np.float32).astype(np.float64)
    return y if mono else y.reshape(-1, 2)


def write_wav(path, y):
    y = np.clip(y, -1, 1)
    if y.ndim == 1:
        y = np.stack([y, y], 1)
    pcm = (y * 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-", path],
                   input=pcm, check=True)


# ---------------------------------------------------------------- analysis

def analyze(path):
    sr, hop = 22050, 256
    y = decode(path, sr, mono=True)
    fps = sr / hop
    n = len(y) // hop - 4
    frames = np.lib.stride_tricks.sliding_window_view(y, 1024)[::hop][:n] * np.hanning(1024)
    spec = np.log1p(np.abs(np.fft.rfft(frames, axis=1)))
    low = np.maximum(0, np.diff(spec[:, :14], axis=0)).sum(1)  # kick band (< ~300 Hz)
    full = np.maximum(0, np.diff(spec, axis=0)).sum(1)
    env = low / (low.max() + 1e-9) + 0.5 * full / (full.max() + 1e-9)
    e = env - env.mean()
    ac = np.correlate(e, e, "full")[len(e) - 1:]
    lags = np.arange(int(fps * 60 / 190), int(fps * 60 / 60))
    bpm0 = 60 * fps / lags[np.argmax(ac[lags])]
    while bpm0 < 95:
        bpm0 *= 2
    while bpm0 > 160:
        bpm0 /= 2
    best = (-1, bpm0, 0.0)
    for bpm in np.arange(bpm0 - 2, bpm0 + 2, 0.02):
        p = 60 / bpm
        for ph in np.arange(0, p, 0.005):
            idx = (np.arange(ph, len(y) / sr - 0.1, p) * fps).astype(int)
            idx = idx[idx < len(low)]
            sc = low[idx].mean()
            if sc > best[0]:
                best = (sc, bpm, ph)
    _, bpm, phase = best
    bar = 240 / bpm
    nb = int((len(y) / sr - phase) // bar)
    rms = np.array([np.sqrt(np.mean(y[int((phase + i * bar) * sr):int((phase + (i + 1) * bar) * sr)] ** 2)) + 1e-9 for i in range(nb)])
    db = 20 * np.log10(rms)
    jumps = [(db[i] - db[max(0, i - 2):i].mean(), i) for i in range(4, max(5, nb - 3))]
    drop_bar = max(jumps)[1] if jumps else 0
    return {"bpm": round(float(bpm), 2), "first_beat": round(float(phase), 3), "bar_seconds": round(bar, 4),
            "drop_bar": int(drop_bar), "drop_time": round(float(phase + drop_bar * bar), 3),
            "drop_rise_db": round(float(max(jumps)[0]) if jumps else 0.0, 1), "duration": round(len(y) / sr, 2),
            "bar_db": [round(float(v), 1) for v in db]}


# ---------------------------------------------------------------- synthesis helpers

def lp(x, fc, order=4):
    """lowpass via FFT (fine for short notes)"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / np.sqrt(1 + (f / max(fc, 20)) ** (2 * order))
    return np.fft.irfft(X, len(x))


def hp(x, fc, order=4):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR) + 1e-6
    X *= 1 / np.sqrt(1 + (fc / f) ** (2 * order))
    return np.fft.irfft(X, len(x))


def bp(x, lo, hi):
    return hp(lp(x, hi, 3), lo, 3)


def saw(freq, n, detune=0.0):
    t = np.arange(n) / SR
    out = np.zeros(n)
    for d in (-detune, 0, detune) if detune else (0,):
        ph = (t * freq * (1 + d) + rng.random()) % 1
        out += 2 * ph - 1
    return out / (3 if detune else 1)


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)


def kick(n=int(0.42 * SR)):
    t = np.arange(n) / SR
    f = 46 + 110 * np.exp(-t * 30)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6.5)
    click = hp(rng.standard_normal(n) * np.exp(-t * 900), 2000) * 0.25
    return np.tanh((body + click) * 1.6) * 0.95


def clap(n=int(0.3 * SR)):
    t = np.arange(n) / SR
    e = sum(np.exp(-np.maximum(0, t - k) * 180) * (t >= k) for k in (0, 0.011, 0.022)) + 0.6 * np.exp(-np.maximum(0, t - 0.03) * 16) * (t >= 0.03)
    return bp(rng.standard_normal(n), 900, 5000) * e * 0.55


def hat(n, decay):
    return hp(rng.standard_normal(n), 7000) * env(n, 0.0005, decay) * 0.35


NOTE = {"A": 55.0, "F": 43.65, "C": 65.41, "G": 49.0, "D": 73.42, "E": 41.2}
CHORDS = {"A": [220.0, 261.63, 329.63], "F": [174.61, 220.0, 261.63], "C": [261.63, 329.63, 392.0], "G": [196.0, 246.94, 293.66]}
PROG = ["A", "A", "F", "G"]


def make(out, bpm=124.0, bars=31, drop=15, seed=1):
    global rng
    rng = np.random.default_rng(seed)
    beat = 60 / bpm
    step = beat / 4
    N = int((bars * 4 * beat + 1.5) * SR)
    L, R = np.zeros(N), np.zeros(N)
    duck = np.ones(N)

    def put(sig, at, gain=1.0, pan=0.0):
        i = int(at * SR)
        if i >= N:
            return
        j = min(N, i + len(sig))
        s = sig[:j - i] * gain
        L[i:j] += s * (1 - max(0, pan))
        R[i:j] += s * (1 + min(0, pan))

    K = kick()
    kick_env = np.exp(-np.arange(int(0.3 * SR)) / SR * 9)
    for b in range(bars):
        chord = PROG[b % 4]
        build = b < drop
        prog = b / max(1, drop)  # 0 -> 1 through the build
        silent = b == drop - 1  # the suspense bar: no kick, roll + riser
        outro = b >= bars - 2
        for q in range(4):
            t0 = (b * 4 + q) * beat
            if not silent and not (outro and b == bars - 1 and q > 0):
                put(K, t0, 0.55 if b < 2 else (0.62 if build else 0.7))
                i = int(t0 * SR)
                j = min(N, i + len(kick_env))
                duck[i:j] = np.minimum(duck[i:j], 1 - 0.7 * kick_env[:j - i])
            # hats
            if b >= 1 and not silent:
                put(hat(int(0.15 * SR), 0.09), t0 + beat / 2, 0.55 if b >= 2 else 0.3, 0.3)
            for s in range(4):
                if not silent and (b >= 0):
                    put(hat(int(0.05 * SR), 0.018), t0 + s * step, 0.22 if s % 2 else 0.12, -0.3)
            # clap on 2 and 4
            if b >= 2 and q in (1, 3) and not silent and not (outro and b == bars - 1):
                put(clap(), t0, 0.8)
            # rolling bass on the 16ths between kicks
            if b >= 2 and not silent and not (b == bars - 1):
                for s in (1, 2, 3):
                    f = NOTE[chord] * (2 if s == 2 else 1)
                    n = int(step * 0.95 * SR)
                    cut = 280 + (900 * prog if build else 1300)
                    put(lp(saw(f, n, 0.004), cut) * env(n, 0.002, 0.09), t0 + s * step, 0.3 + 0.15 * (0 if build else 1) + 0.1 * prog * build)
        # stabs: syncopated chord hits
        if b >= 4 and not silent and b < bars - 1:
            cut = 600 + 2400 * prog if build else 4200
            for s in (2, 7, 10, 14):
                n = int(0.2 * SR)
                sig = sum(saw(f, n, 0.006) for f in CHORDS[chord]) / 3
                put(lp(sig, cut, 3) * env(n, 0.002, 0.08), b * 4 * beat + s * step, 0.2 + 0.2 * prog if build else 0.45, 0.25 if s % 2 else -0.25)
        # pad in the drop
        if not build and not outro:
            n = int(4 * beat * SR)
            sig = sum(saw(f / 2, n, 0.008) for f in CHORDS[chord]) / 3
            fade = np.minimum(1, np.arange(n) / (0.3 * SR)) * np.minimum(1, (n - np.arange(n)) / (0.3 * SR))
            put(lp(sig, 1400, 2) * fade, b * 4 * beat, 0.22)
        # suspense bar: clap roll and riser
        if silent:
            for k in range(16):
                put(clap(int(0.12 * SR)), b * 4 * beat + k * step, 0.15 + 0.55 * k / 15)
        if b in (drop - 2, drop - 1):
            n = int(4 * beat * SR)
            t = np.arange(n) / SR
            off = (b - (drop - 2)) * 0.5
            rise = (off + t / (8 * beat)) ** 2
            noise = rng.standard_normal(n)
            blocks = np.array_split(np.arange(n), 16)
            sweep = np.zeros(n)
            for bi, idx in enumerate(blocks):
                fc = 500 + 9000 * (off + bi / 32) ** 2
                sweep[idx] = lp(noise[idx], fc, 2)
            put(sweep * rise * 0.22, b * 4 * beat)
    # crash on the drop
    n = int(2.2 * SR)
    put(hp(rng.standard_normal(n), 5000) * env(n, 0.001, 0.7) * 0.5, drop * 4 * beat)
    # final hit and tail on the last downbeat
    put(K, (bars - 1) * 4 * beat, 0.3)
    master = np.stack([L, R], 1)
    master = np.tanh(master * 1.1) / np.tanh(1.1)
    master /= max(1e-9, np.abs(master).max()) / 0.89
    write_wav(out, master[: int(bars * 4 * beat * SR)])
    return {"bpm": bpm, "first_beat": 0.0, "drop_time": round(drop * 4 * beat, 3), "duration": round(bars * 4 * beat, 3)}


# ---------------------------------------------------------------- effects + mix

def whoosh(n=int(0.7 * SR)):
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    for bi, idx in enumerate(np.array_split(np.arange(n), 14)):
        x = bi / 13
        fc = 400 + 6000 * np.sin(np.pi * x) ** 2
        out[idx] = lp(noise[idx], fc, 2)
    e = np.sin(np.pi * np.clip(t / (n / SR), 0, 1)) ** 3
    return out * e * 0.45


def pop(n=int(0.08 * SR)):
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * np.cumsum(900 * np.exp(-t * 40) + 250) / SR) * np.exp(-t * 45) * 0.5


def tick(n=int(0.05 * SR)):
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * 2000 * t) * np.exp(-t * 90) * 0.4


def hit(n=int(0.9 * SR)):
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * np.cumsum(60 + 80 * np.exp(-t * 20)) / SR) * np.exp(-t * 4) + lp(rng.standard_normal(n), 3000) * np.exp(-t * 9) * 0.4) * 0.6


def mix(video, music, events, out):
    ev = json.load(open(events))
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                               capture_output=True, text=True, check=True).stdout)
    n = int(dur * SR)
    m = decode(music)
    start = int(max(0.0, ev.get("music_start", 0.0)) * SR)
    m = m[start:]
    while len(m) < n:
        m = np.concatenate([m, m])
    m = m[:n].copy()
    fade_in, fade_out = int(0.03 * SR), int(min(1.2, dur / 10) * SR)
    m[:fade_in] *= np.linspace(0, 1, fade_in)[:, None]
    m[-fade_out:] *= np.linspace(1, 0, fade_out)[:, None]
    rms = np.sqrt(np.mean(m ** 2)) + 1e-9
    m *= 0.2 / rms  # about -14 dBFS
    fx = np.zeros(n)
    for key, fn, g in (("whoosh", whoosh, 0.5), ("pop", pop, 0.35), ("tick", tick, 0.4), ("hit", hit, 0.5)):
        for at in ev.get(key, []):
            sig = fn()
            if key == "whoosh":
                at -= len(sig) / SR * 0.55  # loudest point on the cut
            i = int(max(0, at) * SR)
            j = min(n, i + len(sig))
            if i < n:
                fx[i:j] += sig[:j - i] * g
    y = m + fx[:, None]
    y = np.tanh(y * 1.1) / np.tanh(1.1)
    y /= max(1.0, np.abs(y).max() / 0.79)  # about -2 dBFS, room for AAC overshoot
    tmp = out + ".wav"
    write_wav(tmp, y)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", tmp, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
    import os
    os.remove(tmp)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "analyze":
        print(json.dumps(analyze(sys.argv[2]), indent=1))
    elif cmd == "make":
        import argparse
        ap = argparse.ArgumentParser()
        ap.add_argument("out")
        ap.add_argument("--bpm", type=float, default=124)
        ap.add_argument("--bars", type=int, default=31)
        ap.add_argument("--drop", type=int, default=15)
        ap.add_argument("--seed", type=int, default=1)
        a = ap.parse_args(sys.argv[2:])
        print(json.dumps(make(a.out, a.bpm, a.bars, a.drop, a.seed)))
    elif cmd == "mix":
        mix(*sys.argv[2:6])
    else:
        sys.exit(__doc__)
