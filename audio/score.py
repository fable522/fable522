#!/usr/bin/env python3
"""Original score and sound design for FABLE 5.2, synthesized from scratch (numpy + scipy).

Every cue is locked to the picture timeline in film/film.js.
    python audio/score.py out/score.wav
"""
import sys

import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
DUR = 70.0
NS = int(SR * DUR)
rng = np.random.default_rng(52)

dry = np.zeros((NS, 2))
wet = np.zeros((NS, 2))  # reverb send

# picture sync points
TYPE1 = [1.00, 1.14, 1.26, 1.41, 1.62, 1.80, 1.93, 2.05, 2.19, 2.40, 2.58, 2.80, 2.98, 3.10, 3.24, 3.36, 3.50, 3.63, 3.95]
TEXT2 = "What shall we write next?"
TYPE2, _sp = [], 0
for _k, _ch in enumerate(TEXT2):
    TYPE2.append(66.3 + 0.085 * _k + 0.05 * _sp)
    if _ch == " ":
        _sp += 1
BANG, REVEAL = 6.0, 57.0
FIG_T0 = [37.6, 42.6, 47.0]
METEORS = [(38.5, 0.1, 0.5), (41.0, -0.6, -0.2), (45.7, 0.5, 0.1), (49.5, 0.6, 0.0)]
LEAF_T = [27.8 + 1.25 * i for i in range(5)]


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def tt(d):
    return np.arange(int(d * SR)) / SR


def place(bus, t0, mono, pan=0.0, gain=1.0):
    i0 = int(t0 * SR)
    if i0 >= NS:
        return
    n = min(len(mono), NS - i0)
    th = (pan + 1) * np.pi / 4
    bus[i0:i0 + n, 0] += mono[:n] * np.cos(th) * gain
    bus[i0:i0 + n, 1] += mono[:n] * np.sin(th) * gain


def send(t0, mono, pan=0.0, d=1.0, w=0.3):
    place(dry, t0, mono, pan, d)
    place(wet, t0, mono, pan, w)


def lowpass(x, fc, order=2):
    return signal.sosfilt(signal.butter(order, fc, "low", fs=SR, output="sos"), x, axis=0)


def pad(t0, dur, notes, amp=0.1, attack=1.5, release=3.0, cut=(350, 2400), shape="swell", w=0.5):
    """Detuned-saw string pad with a moving low-pass (crossfade of two static filters)."""
    i0 = int(t0 * SR)
    n = min(int((dur + release) * SR), NS - i0)
    t = np.arange(n) / SR
    env = np.clip(t / attack, 0, 1) ** 1.3 * np.where(t < dur, 1.0, np.exp(-(t - dur) * 4.0 / release))
    out = np.zeros((n, 2))
    for k, nt in enumerate(notes):
        g = 1.0 / (1 + 0.15 * k)
        for j, dt in enumerate((-0.09, 0.0, 0.09)):
            saw = 2 * ((midi(nt + dt) * t + rng.random()) % 1.0) - 1
            th = (0.7 * (j - 1) * (1 if k % 2 else -1) + 1) * np.pi / 4
            out[:, 0] += saw * np.cos(th) * g
            out[:, 1] += saw * np.sin(th) * g
    out /= len(notes) * 1.6
    lo, hi = lowpass(out, cut[0]), lowpass(out, cut[1])
    u = np.clip(t / dur, 0, 1)
    m = {"swell": np.sin(np.pi * u) ** 1.2, "open": u ** 1.5, "close": (1 - u) ** 1.5,
         "dark": np.full(n, 0.15), "bright": np.full(n, 0.8)}[shape][:, None]
    y = (lo * (1 - m) + hi * m) * env[:, None] * amp
    y *= (1 + 0.06 * np.sin(2 * np.pi * 0.23 * t + rng.random() * 6))[:, None]
    dry[i0:i0 + n] += y
    wet[i0:i0 + n] += y * w


def sub(t0, dur, note, amp=0.2, attack=0.8, release=2.0):
    n = min(int((dur + release) * SR), NS - int(t0 * SR))
    t = np.arange(n) / SR
    env = np.clip(t / attack, 0, 1) * np.where(t < dur, 1.0, np.exp(-(t - dur) * 4.0 / release))
    f = midi(note)
    place(dry, t0, (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(4 * np.pi * f * t)) * env, 0, amp)


def bell(f, dur=3.2, bright=1.0):
    t = tt(dur)
    s = np.zeros_like(t)
    for r, a, d in ((1.0, 1.0, 1.0), (2.0, 0.45, 1.7), (2.76, 0.3 * bright, 2.6), (5.4, 0.16 * bright, 4.2), (8.93, 0.07 * bright, 6.5)):
        if f * r < 15000:
            s += a * np.sin(2 * np.pi * f * r * t + rng.random() * 6.28) * np.exp(-t * d * 4.5 / dur)
    return s * np.minimum(1, t / 0.004)


def pluck(f, dur=1.1, bright=1.0):
    t = tt(dur)
    s = np.zeros_like(t)
    for k in range(1, 16):
        if f * k > 9000:
            break
        s += (1 / k) * np.sin(2 * np.pi * f * k * t) * np.exp(-t * (3.0 + 1.6 * k / bright))
    return s * np.minimum(1, t / 0.003)


# noise filter bank for whooshes, risers and washes
FC = np.geomspace(120, 11000, 14)
_noise = rng.standard_normal(NS)
BANDS = []
for fc in FC:
    b = signal.sosfilt(signal.butter(2, [fc / 1.25, fc * 1.25], "band", fs=SR, output="sos"), _noise)
    BANDS.append(b / np.sqrt(np.mean(b ** 2)))


def whoosh(t0, dur, f0, f1, amp, width=0.55, shape="hump", pan=(-0.4, 0.4), w=0.4, curve=1.0):
    i0 = int(t0 * SR)
    n = min(int(dur * SR), NS - i0)
    u = np.arange(n) / n
    fcur = f0 * (f1 / f0) ** (u ** curve)
    out = np.zeros(n)
    for fc, b in zip(FC, BANDS):
        out += b[i0:i0 + n] * np.exp(-0.5 * (np.log2(fcur / fc) / width) ** 2)
    env = {"hump": np.sin(np.pi * u) ** 1.5,
           "rise": u ** 2.5 * np.minimum(1, (1 - u) / 0.01),
           "fall": (1 - u) ** 2.2 * np.minimum(1, u / 0.004)}[shape]
    out *= env * amp
    th = (np.linspace(pan[0], pan[1], n) + 1) * np.pi / 4
    st = np.stack([out * np.cos(th), out * np.sin(th)], 1)
    dry[i0:i0 + n] += st
    wet[i0:i0 + n] += st * w


def boom(t0, amp=0.9, f0=120.0, f1=31.0, dur=4.0):
    t = tt(dur)
    f = f1 + (f0 - f1) * np.exp(-t * 9)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.3)
    s = np.tanh(s * 2.4) / np.tanh(2.4) * np.minimum(1, t / 0.002)
    place(dry, t0, s, 0, amp)
    whoosh(t0, 3.2, 6000, 260, amp * 0.42, width=1.5, shape="fall", pan=(0, 0), w=0.9)


def click(t0, amp=0.2, pan=0.0):
    n = int(0.05 * SR)
    t = np.arange(n) / SR
    nz = rng.standard_normal(n) * np.exp(-t * 220)
    nz = signal.sosfilt(signal.butter(2, [1800, 6500], "band", fs=SR, output="sos"), nz)
    thump = np.sin(2 * np.pi * (165 + rng.random() * 30) * t) * np.exp(-t * 90) * 0.6
    tick = np.sin(2 * np.pi * (2400 + rng.random() * 500) * t) * np.exp(-t * 300) * 0.25
    send(t0, nz * 1.4 + thump + tick, pan, amp, amp * 0.22)


def gliss(t0, dur, f0, f1, amp, trem=(0.0, 0.0), w=0.5):
    """Rising tone with an optional accelerating tremolo."""
    t = tt(dur)
    u = t / dur
    f = f0 * (f1 / f0) ** u
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)
    if trem[1] > 0:
        rate = trem[0] * (trem[1] / trem[0]) ** u
        s *= 0.55 + 0.45 * np.sin(2 * np.pi * np.cumsum(rate) / SR)
    s *= u ** 2 * np.minimum(1, (1 - u) / 0.01)
    send(t0, s, 0, amp, amp * w)


# ---------------------------------------------------------------- harmony
PADS = {
    "Dm9": [38, 45, 53, 60, 64, 69], "Bb": [34, 41, 50, 57, 60, 65], "F": [41, 48, 53, 57, 64, 69],
    "C": [36, 43, 52, 55, 62, 67], "A": [33, 45, 52, 57, 61, 64], "Asus": [33, 45, 52, 57, 62, 64],
    "Gm9": [31, 43, 50, 58, 65, 69], "D": [38, 45, 50, 54, 57, 62, 66, 69], "G/D": [38, 43, 50, 55, 59, 62, 67, 71],
    "Dadd9": [38, 45, 50, 57, 64, 66],
}
ARPT = {
    "F": [53, 57, 60, 65, 69, 72, 77], "C": [52, 55, 60, 64, 67, 72, 76], "Dm": [50, 53, 57, 62, 65, 69, 74],
    "Bb": [50, 53, 58, 62, 65, 70, 74], "A": [49, 52, 57, 61, 64, 69, 73],
}

# ---- prelude: a dark room, a cursor, a first line
pad(0.0, 6.0, [26, 38, 45], amp=0.11, attack=3.0, release=0.5, cut=(130, 520), shape="open", w=0.6)
whoosh(0.0, 6.0, 300, 900, 0.012, width=1.2, shape="hump", w=0.5)
for i, t in enumerate(TYPE1):
    click(t, 0.17 + 0.05 * rng.random(), pan=-0.25 + 0.5 * i / len(TYPE1))
send(TYPE1[-1], bell(midi(69), 3.0, 0.6), 0.1, 0.035, 0.11)
send(TYPE1[-1] + 0.02, bell(midi(76), 3.0, 0.5), -0.1, 0.02, 0.08)
# charge
whoosh(4.6, 1.4, 250, 8000, 0.34, width=0.8, shape="rise", pan=(-0.7, 0.7), w=0.3, curve=1.6)
gliss(4.7, 1.3, 73.4, 293.7, 0.2, trem=(3.0, 26.0))

# ---- I. the spark
boom(BANG, 1.0)
for i, n in enumerate([50, 57, 62, 65, 69, 76]):
    send(BANG + 0.02 * i, bell(midi(n), 5.0, 1.2), (-1) ** i * 0.4, 0.05, 0.16)
pad(BANG, 4.6, PADS["Dm9"], amp=0.2, attack=0.35, release=3.0, cut=(420, 3000), shape="swell", w=0.6)
pad(10.6, 4.6, PADS["Bb"], amp=0.18, attack=1.6, release=3.0, cut=(420, 2600), shape="swell", w=0.6)
sub(BANG + 0.6, 4.0, 26, 0.2)
sub(10.6, 4.4, 34, 0.15)
for t, n in ((8.0, 74), (9.0, 81), (10.33, 79), (11.67, 77), (13.0, 76), (14.0, 74)):
    send(t, bell(midi(n), 4.0, 0.9), 0.2 * np.sin(t), 0.06, 0.2)
for _ in range(46):  # stardust
    t = 6.4 + 8.6 * rng.random()
    n = rng.choice([86, 88, 89, 93, 96, 98, 101])
    send(t, bell(midi(n), 1.6, 0.4), rng.uniform(-0.9, 0.9), 0.008, 0.045)

# ---- II. the weave / III. the page: a 16th-note thread that never drops a stitch
STEP = 60 / 90 / 4
ARP = [0, 2, 4, 3, 5, 4, 6, 5, 4, 3, 5, 2, 4, 1, 3, 2]
SECT = [(15.2, "F"), (18.4, "C"), (21.5, "Dm"), (23.9, "Bb"), (26.2, "F"), (29.8, "A"), (34.0, None)]
k, t = 0, 15.2
while t < 33.9:
    chord = [c for s, c in SECT if s <= t + 1e-6][-1]
    level = np.interp(t, [15.2, 20.0, 26.2, 27.5, 32.4, 33.9], [0.02, 0.13, 0.12, 0.065, 0.055, 0.0])
    brightness = np.interp(t, [15.2, 21.5, 26.2, 33.9], [0.7, 1.5, 1.1, 0.8])
    acc = 1.0 if k % 4 == 0 else (0.75 if k % 2 == 0 else 0.55)
    send(t, pluck(midi(ARPT[chord][ARP[k % 16]]), 1.1, brightness), 0.55 * (-1) ** k, level * acc, level * acc * 0.55)
    if k % 8 == 4 and t > 20:
        send(t, pluck(midi(ARPT[chord][ARP[(k + 5) % 16]] + 12), 0.9, 1.2), -0.3, level * 0.45, level * 0.4)
    k += 1
    t += STEP
pad(15.2, 3.2, PADS["F"], amp=0.11, attack=1.8, release=2.5, cut=(380, 2000), shape="open")
pad(18.4, 3.1, PADS["C"], amp=0.14, attack=1.0, release=2.5, cut=(420, 2600), shape="open")
pad(21.5, 2.4, PADS["Dm9"], amp=0.16, attack=0.8, release=2.5, cut=(450, 2800), shape="swell")
pad(23.9, 2.3, PADS["Bb"], amp=0.17, attack=0.8, release=2.5, cut=(450, 3000), shape="open")
pad(26.2, 3.6, PADS["F"], amp=0.17, attack=0.5, release=3.0, cut=(420, 2400), shape="swell", w=0.6)
pad(29.8, 3.6, PADS["A"], amp=0.15, attack=1.2, release=3.0, cut=(400, 2200), shape="swell", w=0.6)
for t0, n in ((15.2, 29), (18.4, 36), (21.5, 26), (23.9, 34), (26.2, 29), (29.8, 33)):
    sub(t0, 2.6, n, 0.15, attack=0.5)
whoosh(21.5, 4.7, 300, 2600, 0.085, width=0.9, shape="hump", pan=(-0.8, 0.8), w=0.5)  # the cloth folds
send(26.2, bell(midi(65), 4.5, 1.0), 0, 0.07, 0.2)
send(26.22, bell(midi(72), 4.5, 1.0), 0.3, 0.05, 0.16)
for t, n in ((27.0, 77), (28.0, 84), (29.33, 81), (30.67, 79), (32.0, 76)):
    send(t, bell(midi(n), 4.0, 0.9), -0.2 * np.sin(t), 0.055, 0.19)
for i, t in enumerate(LEAF_T):  # pages turning, right to left
    whoosh(t + 0.25, 1.5, 1400, 5200, 0.075, width=0.7, shape="hump", pan=(0.6, -0.6), w=0.35)
for _ in range(60):  # glyphs lifting off the page
    t = 27.6 + 8.0 * np.sqrt(rng.random())
    n = rng.choice([84, 88, 89, 93, 96, 100, 101])
    send(t, bell(midi(n), 1.3, 0.5), rng.uniform(-0.9, 0.9), 0.007, 0.04)

# ---- the ascent
pad(33.4, 2.2, PADS["Bb"], amp=0.13, attack=1.0, release=2.5, cut=(380, 2400), shape="open", w=0.7)
pad(35.5, 2.1, PADS["C"], amp=0.14, attack=0.9, release=3.5, cut=(420, 3000), shape="open", w=0.7)
whoosh(33.4, 4.3, 500, 6500, 0.075, width=0.9, shape="hump", pan=(0, 0), w=0.6, curve=1.3)
gliss(33.6, 4.0, 146.8, 587.3, 0.035, w=1.0)

# ---- IV. the fables: three constellations
for (t0, dur, ch) in ((37.6, 5.0, "Dm9"), (42.6, 4.4, "Bb"), (47.0, 4.0, "Gm9")):
    pad(t0, dur, PADS[ch], amp=0.08, attack=2.0, release=3.5, cut=(300, 1500), shape="swell", w=0.8)
    sub(t0, dur - 0.5, PADS[ch][0] if PADS[ch][0] >= 31 else PADS[ch][0] + 12, 0.09, attack=1.5)
PINGS = [[74, 77, 81, 84, 86, 88, 93], [70, 74, 77, 81, 82, 86, 89], [74, 77, 79, 82, 86, 89, 91]]
for fi, t0 in enumerate(FIG_T0):
    whoosh(t0, 2.8, 2500, 7500, 0.022, width=0.6, shape="hump", pan=(-0.5, 0.5), w=0.7)  # the figure is drawn
    for j, si in enumerate(range(0, 20, 3)):  # its principal stars ignite
        ts = t0 + (0.06 + 0.5 * si / 20) * 2.6
        send(ts, bell(midi(PINGS[fi][j]), 3.5, 0.8), -0.6 + 1.2 * j / 6, 0.036, 0.15)
    send(t0 + 2.75, bell(midi(PINGS[fi][0] - 12), 5.0, 0.7), 0, 0.05, 0.2)
for t, p0, p1 in METEORS:
    whoosh(t, 0.75, 7000, 2200, 0.05, width=0.45, shape="hump", pan=(p0, p1), w=0.5)

# ---- the jump
pad(51.0, 3.0, PADS["Asus"], amp=0.13, attack=1.8, release=1.5, cut=(350, 2200), shape="open", w=0.5)
pad(54.0, 2.9, PADS["A"], amp=0.2, attack=1.0, release=0.25, cut=(500, 3800), shape="open", w=0.5)
whoosh(51.0, 5.95, 180, 7500, 0.42, width=0.9, shape="rise", pan=(-0.8, 0.8), w=0.3, curve=1.4)
gliss(51.4, 5.55, 55.0, 440.0, 0.24, trem=(2.0, 22.0))
t, gap = 52.0, 0.62
while t < 56.85:  # accelerating pulse
    u = (t - 52.0) / 4.85
    th = tt(0.3)
    send(t, np.sin(2 * np.pi * (70 - 25 * th / 0.3) * th) * np.exp(-th * 16), 0, 0.12 + 0.3 * u, 0.02)
    t += gap
    gap = max(0.075, gap * 0.9)

# ---- the reveal: D major
boom(REVEAL, 1.0, f0=130.0, f1=36.7)
pad(REVEAL, 3.6, PADS["D"], amp=0.3, attack=0.06, release=2.5, cut=(600, 4200), shape="close", w=0.6)
pad(60.6, 1.8, PADS["G/D"], amp=0.22, attack=0.7, release=2.0, cut=(500, 3000), shape="swell", w=0.6)
pad(62.4, 1.9, PADS["D"], amp=0.22, attack=0.7, release=4.5, cut=(450, 2600), shape="close", w=0.7)
sub(REVEAL + 0.5, 6.4, 26, 0.24, attack=0.6, release=3.0)
for i, n in enumerate([50, 57, 62, 66, 69, 74, 78, 81, 86]):
    send(REVEAL + 0.03 * i, bell(midi(n), 6.0, 1.3), (-1) ** i * 0.5, 0.06, 0.18)
whoosh(REVEAL, 5.5, 9000, 2400, 0.13, width=1.1, shape="fall", pan=(0, 0), w=0.9)
for t, n in ((57.67, 74), (58.33, 81), (59.33, 79), (60.0, 78), (60.67, 79), (61.33, 83), (62.4, 81), (63.2, 86)):
    send(t, bell(midi(n), 4.5, 1.0), 0.25 * np.sin(t * 2), 0.085, 0.24)
    send(t, bell(midi(n - 12), 3.5, 0.6), -0.25 * np.sin(t * 2), 0.04, 0.12)
for t0, d in ((57.5, 1.9), (61.6, 2.2)):  # light sweeping across the letters
    whoosh(t0, d, 3500, 9500, 0.035, width=0.5, shape="hump", pan=(-0.8, 0.8), w=0.6)

# ---- coda: the cursor returns
pad(64.2, 4.6, PADS["Dadd9"], amp=0.1, attack=1.5, release=1.2, cut=(280, 1300), shape="close", w=0.8)
whoosh(64.2, 3.0, 5000, 900, 0.045, width=0.9, shape="hump", pan=(0.5, -0.5), w=0.6)
for i, t in enumerate(TYPE2):
    click(t, 0.16 + 0.05 * rng.random(), pan=-0.3 + 0.6 * i / len(TYPE2))
for n, g in ((62, 0.05), (69, 0.045), (74, 0.04), (78, 0.025)):
    send(TYPE2[-1] + 0.05, bell(midi(n), 3.0, 0.7), 0, g, g * 3)

# ---------------------------------------------------------------- reverb + master
def make_ir(dur=4.4, decay=1.15):
    n = int(dur * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal((n, 2)) * np.exp(-t / decay)[:, None]
    m = np.clip(t / 1.2, 0, 1)[:, None]
    ir = ir * (1 - m) * 0.6 + lowpass(ir, 2800, 1) * (0.4 + 0.6 * m)  # the tail darkens
    ir *= np.minimum(1, t / 0.014)[:, None]
    ir = signal.sosfilt(signal.butter(2, 170, "high", fs=SR, output="sos"), ir, axis=0)
    return ir / np.sqrt((ir ** 2).sum(0)).max()


ir = make_ir()
rev = np.stack([signal.fftconvolve(wet[:, c], ir[:, c])[:NS] for c in range(2)], 1)
mix = dry + rev * 0.9

# breath of silence before each impact
tm = np.arange(NS) / SR
duck = np.ones(NS)
for t0 in (BANG, REVEAL):
    duck *= 1 - 0.93 * np.clip((tm - (t0 - 0.11)) / 0.07, 0, 1) * (tm < t0)
mix *= duck[:, None]

mix = signal.sosfilt(signal.butter(2, 24, "high", fs=SR, output="sos"), mix, axis=0)
mix *= (np.clip(tm / 0.4, 0, 1) * np.clip((69.92 - tm) / 0.9, 0, 1))[:, None]
mix = np.tanh(mix * 1.5 / np.percentile(np.abs(mix), 99.97))  # soft-clip the two impacts, leave the rest linear
mix *= 0.78 / np.abs(mix).max()  # -2 dBFS leaves headroom for AAC overshoot

out_path = sys.argv[1] if len(sys.argv) > 1 else "score.wav"
wavfile.write(out_path, SR, (mix * 32767).astype(np.int16))


def db(x):
    return 20 * np.log10(max(float(x), 1e-9))


print(f"wrote {out_path}: {NS / SR:.2f}s peak {db(np.abs(mix).max()):.1f} dBFS rms {db(np.sqrt(np.mean(mix ** 2))):.1f} dBFS")
for name, a, b in (("prelude", 0.5, 4.6), ("bang", 6.0, 7.5), ("galaxy", 8, 15), ("weave", 17, 21.5), ("book", 26.5, 33),
                   ("sky", 38, 50.5), ("warp", 54, 56.8), ("reveal", 57, 58.5), ("title", 59, 64), ("coda", 66.3, 69)):
    seg = mix[int(a * SR):int(b * SR)]
    lo = lowpass(seg, 200)
    hi = seg - lowpass(seg, 3000)
    print(f"  {name:8s} rms {db(np.sqrt(np.mean(seg ** 2))):6.1f} dB  peak {db(np.abs(seg).max()):6.1f}  <200Hz {db(np.sqrt(np.mean(lo ** 2))):6.1f}  >3kHz {db(np.sqrt(np.mean(hi ** 2))):6.1f}")
