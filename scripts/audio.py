#!/usr/bin/env python3
"""Music and sound for the Wrapped video. numpy only; ffmpeg decodes and encodes.

    python audio.py analyze <track>                       tempo, first beat and drop of a music file (JSON)
    python audio.py make <out.wav> --bpm 124 --bars 31 --drop 15 [--seed 1]
                                                          original techno track: build, a silent bar, drop on bar `drop`
    python audio.py mix <video.mp4> <music.wav|track> <events.json> <out.mp4>
                                                          music + whooshes/pops/ticks, muxed onto the video

    python audio.py demo <out.mp4> [--atonal]              every transition sound in a row, to compare by ear

events.json (written by build.py): {"bpm", "first_beat", "music_start", "prepend_bars", "loop": [a, b], "tonal", "sfx",
    "transitions": [[t, kind]...], "pop": [[t, pan]...], "tick": [t...], "hit": [t...]}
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
    drops = [[round(float(phase + i * bar), 3), round(float(r), 1)] for r, i in jumps if r >= 3.0 and db[i] > db.max() - 6]
    return {"bpm": round(float(bpm), 2), "first_beat": round(float(phase), 3), "bar_seconds": round(bar, 4),
            "drop_bar": int(drop_bar), "drop_time": round(float(phase + drop_bar * bar), 3),
            "drop_rise_db": round(float(max(jumps)[0]) if jumps else 0.0, 1), "duration": round(len(y) / sr, 2),
            "drops": drops, "bar_db": [round(float(v), 1) for v in db]}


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


# ---------------------------------------------------------------- transition sound design
# Every sound is stereo (n, 2) and placed by an anchor: the sample that must land on the cut.
# Tonal parts are in A minor, the key of the generated track; with another track they are left out.

PENTA = [220.0, 261.63, 293.66, 329.63, 392.0]  # A minor pentatonic, A3..G4


def note(i):
    return PENTA[i % 5] * 2 ** (i // 5)


def pan2(x, p):
    a = (np.clip(np.asarray(p, dtype=float), -1, 1) + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], 1) * 1.414


def svf(x, fc, q=0.8, mode="bp"):
    """State-variable filter with a moving cutoff (fc may be an array)."""
    f = 2 * np.sin(np.pi * np.minimum(np.broadcast_to(np.asarray(fc, dtype=float), x.shape), SR / 6.5) / SR)
    d = 1 / q
    lo = bd = 0.0
    out = np.empty_like(x)
    for i in range(len(x)):
        hi = x[i] - lo - d * bd
        bd += f[i] * hi
        lo += f[i] * bd
        out[i] = bd if mode == "bp" else lo if mode == "lp" else hi
    return out


def fade_edges(x, a=0.003, b=0.004):
    na, nb = int(a * SR), int(b * SR)
    x[:na] *= np.linspace(0, 1, na)[:, None] if x.ndim == 2 else np.linspace(0, 1, na)
    x[-nb:] *= np.linspace(1, 0, nb)[:, None] if x.ndim == 2 else np.linspace(1, 0, nb)
    return x


def riser(length, tonal):
    """Reverse-cymbal swell: airy noise opening up and stopping dead on the cut."""
    n = int(length * SR)
    t = np.linspace(0, 1, n)
    fc = 500 * 18 ** (t ** 1.6)
    amp = t ** 2.6
    L = svf(rng.standard_normal(n), fc, 1.4) * amp
    R = svf(rng.standard_normal(n), fc * 1.07, 1.4) * amp
    y = np.stack([L, R], 1) * 0.55
    if tonal:  # a quiet octave glide A3 -> A5 under the air
        f = 220 * 4 ** (t ** 1.4)
        y += pan2(np.sin(2 * np.pi * np.cumsum(f) / SR) * amp * 0.12, 0)
    return fade_edges(y, 0.01, 0.003), n


def impact(size, tonal):
    """Sub thump + soft transient on the cut. size 0.5 = light, 1 = the drop."""
    n = int((0.6 + 0.8 * size) * SR)
    t = np.arange(n) / SR
    root = 55.0 if tonal else 50.0
    f = root * (1 + 1.6 * np.exp(-t * 38))
    sub = np.tanh(np.sin(2 * np.pi * np.cumsum(f) / SR) * 1.8) * np.exp(-t * (6.5 - 3 * size))
    knock = svf(rng.standard_normal(n), 1800, 0.9) * np.exp(-t * 70) * 0.5
    y = pan2(sub * 0.75 + knock, 0) * size
    return fade_edges(y), 0


def subdrop(tonal):
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    f = (110 if tonal else 100) * 0.3 ** (t / 0.9)
    y = np.tanh(np.sin(2 * np.pi * np.cumsum(f) / SR) * 2.2) * np.exp(-t * 3.2) * 0.6
    return fade_edges(pan2(y, 0)), 0


def swipe(p0, p1, length=0.55):
    """A pass-by: band of air sweeping up and back down while it crosses the stereo field."""
    n = int(length * SR)
    t = np.linspace(0, 1, n)
    peak = 0.62
    bell = np.exp(-((t - peak) / 0.2) ** 2)
    fc = 350 + 5200 * bell ** 1.5
    x = svf(rng.standard_normal(n), fc, 2.2) * bell
    body = svf(rng.standard_normal(n), fc * 0.5, 0.7, "lp") * bell * 0.4
    y = pan2(x + body, p0 + (p1 - p0) * t) * 0.6
    return fade_edges(y), int(peak * n)


def stutter(beat, tonal):
    """A snare stutter of 32nd notes over the last beat, rising into the cut."""
    step = beat / 8
    n = int(beat * SR)
    y = np.zeros((n, 2))
    for k in range(8):
        m = int(0.07 * SR)
        tt = np.arange(m) / SR
        snr = svf(rng.standard_normal(m), 1500 + 500 * k, 0.9) * np.exp(-tt * 55)
        tone = np.sin(2 * np.pi * (note(k + 2) if tonal else 180 + 40 * k) * tt) * np.exp(-tt * 40) * 0.5
        g = 0.25 + 0.75 * (k / 7) ** 1.5
        i = int(k * step * SR)
        j = min(n, i + m)
        y[i:j] += pan2((snr + tone)[:j - i] * g * 0.55, 0.35 * (-1) ** k)
    return fade_edges(y), n


def pluck(f, length=0.5, bright=1.0):
    n = int(length * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) + 0.35 * bright * np.sin(4 * np.pi * f * t) * np.exp(-t * 18) + 0.12 * np.sin(6 * np.pi * f * t) * np.exp(-t * 30)
    return x * np.minimum(1, t / 0.002) * np.exp(-t * 7)


def shimmer(beat, tonal):
    """Rising bell arpeggio over one beat, then a high ding on the cut."""
    if not tonal:
        return riser(beat, False)
    step = beat / 8
    n = int((beat + 1.4) * SR)
    y = np.zeros((n, 2))
    for k in range(8):
        s = pluck(note(5 + k), 0.6) * (0.2 + 0.25 * k / 7)
        i = int(k * step * SR)
        y[i:i + len(s)] += pan2(s, 0.5 * (-1) ** k)
    ding = pluck(note(15), 1.4, 0.5) * 0.4 + pluck(note(15) * 1.5, 1.4, 0.3) * 0.15
    i = int(beat * SR)
    y[i:i + len(ding)] += pan2(ding, 0)
    return fade_edges(y), int(beat * SR)


def blip(k, tonal, pan):
    """Card pop: a short pitched blip, climbing the scale card by card."""
    n = int(0.16 * SR)
    t = np.arange(n) / SR
    f0 = note(7 + k) if tonal else 700 + 90 * k
    f = f0 * (1 + 0.9 * np.exp(-t * 90))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 28)
    x += svf(rng.standard_normal(n), 3500, 1.5) * np.exp(-t * 300) * 0.4
    return fade_edges(pan2(x * 0.42, pan)), 0


def block(k, tonal):
    """Countdown tick: a wood-block knock, the last one higher."""
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    f = (note(12) if tonal else 1700) * (1.5 if k == 2 else 1)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * 60) + svf(rng.standard_normal(n), f, 4) * np.exp(-t * 80) * 0.6
    return fade_edges(pan2(x * 0.45, 0)), 0


def reverb_ir(length=1.8, seed=3):
    r = np.random.default_rng(seed)
    n = int(length * SR)
    t = np.arange(n) / SR
    decay = np.exp(-t * 3.4)
    L = lp(r.standard_normal(n), 6000, 2) * decay
    R = lp(r.standard_normal(n), 6000, 2) * decay
    pre = int(0.018 * SR)
    ir = np.zeros((n + pre, 2))
    ir[pre:, 0], ir[pre:, 1] = L, R
    return ir / np.sqrt((ir ** 2).sum(0).mean())


def convolve(x, ir):
    m = len(x) + len(ir) - 1
    size = 1 << (m - 1).bit_length()
    return np.stack([np.fft.irfft(np.fft.rfft(x[:, c], size) * np.fft.rfft(ir[:, c], size), size)[:len(x)] for c in range(2)], 1)


RECIPES = {  # transition kind -> (sound, reverb send) parts
    "iris": [("riser1", 0.3), ("impact_light", 0.15)],
    "bars": [("stutter", 0.25), ("impact_light", 0.15)],
    "star": [("shimmer", 0.5)],
    "up": [("riser_half", 0.3), ("impact_light", 0.1)],
    "zoom": [("riser1", 0.3), ("subdrop", 0.05)],
    "diag": [("swipe_lr", 0.25)],
    "left": [("swipe_rl", 0.25)],
}


PEAK = {"riser1": 0.38, "riser_half": 0.32, "impact_light": 0.42, "impact_big": 0.75, "subdrop": 0.5,
        "stutter": 0.42, "shimmer": 0.45, "swipe_lr": 0.4, "swipe_rl": 0.4}


def sound(name, beat, tonal):
    y, anchor = _sound(name, beat, tonal)
    return y * (PEAK[name] / (np.abs(y).max() + 1e-9)), anchor


def _sound(name, beat, tonal):
    return {
        "riser1": lambda: riser(2 * beat, tonal),
        "riser_half": lambda: riser(beat, tonal),
        "impact_light": lambda: impact(0.5, tonal),
        "impact_big": lambda: impact(1.0, tonal),
        "subdrop": lambda: subdrop(tonal),
        "stutter": lambda: stutter(beat, tonal),
        "shimmer": lambda: shimmer(beat, tonal),
        "swipe_lr": lambda: swipe(-0.8, 0.8),
        "swipe_rl": lambda: swipe(0.8, -0.8),
    }[name]()


# ---------------------------------------------------------------- the user's own sound files
# Roles a sound file can play. Files are sorted by name, or given per role in config.json "sfx".
ROLE_WORDS = [  # checked in this order
    ("pop", ("pop", "blip", "bubble")),
    ("tick", ("tick", "click", "switch", "tock", "knock")),
    ("big", ("big", "boom", "sub drop", "subdrop", "slam")),
    ("swell", ("swell", "riser", "rise", "build", "reverse", "uplifter")),
    ("glitch", ("glitch", "zap", "stutter", "scratch", "laser")),
    ("shimmer", ("shimmer", "chime", "bell", "sparkle", "twinkle")),
    ("impact", ("impact", "hit", "thud", "punch", "kick")),
    ("whoosh", ("whoosh", "swish", "swoosh", "swipe", "woosh", "pass")),
]
ROLE_PEAK = {"whoosh": 0.42, "swell": 0.36, "impact": 0.45, "big": 0.72, "glitch": 0.34, "shimmer": 0.36,
             "pop": 0.34, "tick": 0.38}
FILE_RECIPES = {  # transition kind -> roles (each falls back to the built-in sound when missing)
    "iris": ["whoosh", "impact"], "bars": ["glitch"], "star": ["shimmer"], "up": ["whoosh"],
    "zoom": ["swell", "impact"], "diag": ["whoosh"], "left": ["whoosh"],
}
SYNTH_FOR_ROLE = {"whoosh": "swipe_lr", "swell": "riser1", "impact": "impact_light", "big": "impact_big",
                  "glitch": "stutter", "shimmer": "shimmer"}


def role_of(name):
    n = name.lower()
    for role, words in ROLE_WORDS:
        if any(w in n for w in words):
            return role
    return None


def load_sfx(spec):
    """spec: a folder (files sorted into roles by name) or {"role": [files]}. Returns role -> [(audio, anchor)].
    The anchor is the file's loudest moment, which lands on the cut."""
    import os
    files = {}
    if isinstance(spec, str):
        for f in sorted(os.listdir(spec)):
            r = role_of(os.path.splitext(f)[0])
            if r and not f.startswith("."):
                files.setdefault(r, []).append(os.path.join(spec, f))
    else:
        files = {r: ([v] if isinstance(v, str) else list(v)) for r, v in (spec or {}).items()}
    out = {}
    for r, paths in files.items():
        for path in paths:
            y = decode(path)
            m = np.abs(y).max(1)
            w = int(0.02 * SR)
            e = np.convolve(m, np.ones(w) / w, "same")
            y = y * (ROLE_PEAK.get(r, 0.4) / (m.max() + 1e-9))
            out.setdefault(r, []).append((fade_edges(y.copy(), 0.002, 0.02), int(e.argmax())))
    return out


def prepare_music(m, ev, n):
    """Line the track up: prepend bars of its intro when the drop comes too early, repeat a groove section
    when it is too short, then cut from music_start."""
    bar = 240 / ev.get("bpm", 124)
    fb = int(ev.get("first_beat", 0) * SR)
    k = int(ev.get("prepend_bars", 0))
    if k:
        m = np.concatenate([m[fb:fb + int(k * bar * SR)], m])
    start = int(max(0.0, ev.get("music_start", 0.0)) * SR)
    loop = ev.get("loop")  # [from, to] in seconds of the original track
    if loop and len(m) - start < n:
        a, b = int((loop[0] + k * bar) * SR), int((loop[1] + k * bar) * SR)
        reps = int(np.ceil((n - (len(m) - start)) / max(1, b - a)))
        m = np.concatenate([m[:b]] + [m[a:b]] * reps + [m[b:]])
    m = m[start:]
    while len(m) < n:
        m = np.concatenate([m, m])
    return m[:n].copy()


def mix(video, music, events, out):
    import os
    ev = json.load(open(events))
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                               capture_output=True, text=True, check=True).stdout)
    n = int(dur * SR)
    beat = 60 / ev.get("bpm", 124)
    tonal = bool(ev.get("tonal"))
    m = prepare_music(decode(music), ev, n)
    fade_in, fade_out = int(0.03 * SR), int(min(1.5, dur / 10) * SR)
    m[:fade_in] *= np.linspace(0, 1, fade_in)[:, None]
    m[-fade_out:] *= np.linspace(1, 0, fade_out)[:, None]
    m *= 0.2 / (np.sqrt(np.mean(m ** 2)) + 1e-9)  # about -14 dBFS
    dry, send = np.zeros((n, 2)), np.zeros((n, 2))
    duck = np.ones(n)

    def place(sig_anchor, at, gain=1.0, rev=0.2):
        sig, anchor = sig_anchor
        i = int(at * SR) - anchor
        a, b = max(0, i), min(n, i + len(sig))
        if b <= a:
            return
        part = sig[a - i:b - i] * gain
        dry[a:b] += part
        send[a:b] += part * rev

    def dip(at, depth, rel=0.35):
        i = int(at * SR)
        m_ = min(n - i, int(rel * 3 * SR))
        if m_ > 0:
            t = np.arange(m_) / SR
            duck[i:i + m_] = np.minimum(duck[i:i + m_], 1 - depth * np.exp(-t / rel))

    files = load_sfx(ev["sfx"]) if ev.get("sfx") else {}
    used = {}

    def pick(role):
        """next file for a role (they take turns), or None"""
        if role not in files:
            return None
        i = used.get(role, 0)
        used[role] = i + 1
        return files[role][i % len(files[role])]

    for at, kind in ev.get("transitions", []):
        if files:
            for role in FILE_RECIPES.get(kind, []):
                f = pick(role)
                if f is not None:
                    place(f, at, 1.0, 0.08)
                elif role in SYNTH_FOR_ROLE and role not in ("impact",):
                    place(sound(SYNTH_FOR_ROLE[role], beat, tonal), at, 1.0, 0.25)
        else:
            for name, rev in RECIPES.get(kind, []):
                place(sound(name, beat, tonal), at, 1.0, rev)
        dip(at, 0.3)
    for at in ev.get("hit", []):
        sw, bg = pick("swell"), pick("big")
        place(sw if sw is not None else sound("riser1", beat, tonal), at, 1.0, 0.2)
        place(bg if bg is not None else sound("impact_big", beat, tonal), at, 1.0, 0.15)
        if bg is None:
            place(sound("subdrop", beat, tonal), at, 0.8, 0.05)
        dip(at, 0.45, 0.5)
    for k, at in enumerate(ev.get("tick", [])):
        f = pick("tick")
        place(f if f is not None else block(k, tonal), at, 1.0, 0.3)
    for k, item in enumerate(ev.get("pop", [])):
        at, pan = item if isinstance(item, list) else (item, 0.0)
        f = pick("pop")
        if f is not None:
            f = (f[0] * np.array([1 - max(0, pan), 1 + min(0, pan)]), f[1])
        place(f if f is not None else blip(k, tonal, pan), at, 1.0, 0.35)
    wet = convolve(send, reverb_ir())
    y = m * duck[:, None] + (dry + wet * 0.5) * ev.get("sfx_gain", 0.9)
    y = np.tanh(y * 1.1) / np.tanh(1.1)
    y /= max(1.0, np.abs(y).max() / 0.79)  # about -2 dBFS, room for AAC overshoot
    tmp = out + ".wav"
    write_wav(tmp, y)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", tmp, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
    os.remove(tmp)


def demo(out, bpm=124.0, tonal=True):
    """Every transition sound once, over a plain kick, so they can be compared by ear."""
    beat = 60 / bpm
    kinds = list(RECIPES) + ["hit"]
    n = int((len(kinds) * 2 + 1) * 4 * beat * SR)
    y = np.zeros((n, 2))
    K = kick()
    for i in range(0, int(n / SR / beat)):
        j = int(i * beat * SR)
        y[j:j + len(K)] += pan2(K[:n - j], 0) * 0.35
    ev = {"bpm": bpm, "tonal": tonal, "transitions": [], "hit": []}
    for i, kind in enumerate(kinds):
        at = (i * 2 + 1) * 4 * beat
        (ev["hit"] if kind == "hit" else ev["transitions"]).append(at if kind == "hit" else [at, kind])
    ev["tick"] = [(len(kinds) * 2) * 4 * beat + k * beat for k in (1, 2, 3)]
    tmpv = out + ".silent.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=black:s=320x240:d={n / SR}", tmpv], check=True)
    music = out + ".beat.wav"
    write_wav(music, y)
    evp = out + ".json"
    json.dump(ev, open(evp, "w"))
    mix(tmpv, music, evp, out)
    import os
    for p in (tmpv, music, evp):
        os.remove(p)
    return {"order": kinds + ["countdown ticks"], "seconds_each": round(8 * beat, 2)}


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
    elif cmd == "demo":
        print(json.dumps(demo(sys.argv[2], tonal="--atonal" not in sys.argv)))
    else:
        sys.exit(__doc__)
