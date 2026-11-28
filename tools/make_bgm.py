"""Generate a soft music-box BGM loop for the promo video — 36s, C-Am-F-G, 100BPM."""
import os

import numpy as np

SR = 44100
DUR = 36.0
BPM = 100
BEAT = 60.0 / BPM  # 0.6s
EIGHTH = BEAT / 2  # 0.3s

N = int(SR * DUR)
mix = np.zeros(N + SR * 4)  # headroom for tails

NOTE = {
    "A3": 220.00, "B3": 246.94, "C4": 261.63, "D4": 293.66, "E4": 329.63,
    "F3": 174.61, "F4": 349.23, "G3": 196.00, "G4": 392.00, "A4": 440.00,
    "C5": 523.25, "D5": 587.33, "E5": 659.25, "F5": 698.46, "G5": 783.99, "A5": 880.00,
}


def music_box(freq, dur, amp, start):
    """Metallic music-box pluck: inharmonic sine partials with exponential decay."""
    n = int(SR * dur)
    t = np.arange(n) / SR
    env = np.exp(-t * 3.2)
    w = (
        0.62 * np.sin(2 * np.pi * freq * t)
        + 0.26 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 3)
        + 0.10 * np.sin(2 * np.pi * freq * 3.01 * t) * np.exp(-t * 5)
        + 0.06 * np.sin(2 * np.pi * freq * 4.18 * t) * np.exp(-t * 7)
    )
    # soften attack click
    a = max(1, int(SR * 0.004))
    w[:a] *= np.linspace(0, 1, a)
    s = int(start * SR)
    seg = amp * env * w
    end = min(len(mix), s + len(seg))
    mix[s:end] += seg[: end - s]


# chord voicing: [bass, t3, t5, octave]
CHORDS = [
    ("C4", "E4", "G4", "C5"),
    ("A3", "C4", "E4", "A4"),
    ("F3", "A3", "C4", "F4"),
    ("G3", "B3", "D4", "G4"),
]
# gentle melody per chord, one note per beat (4 beats)
MELODY = [
    ("E5", "G5", "A5", "G5"),
    ("E5", "C5", "A4", "C5"),
    ("A4", "C5", "F5", "E5"),
    ("D5", "G5", "A5", "G5"),
]

CHORD_LEN = 4 * BEAT  # 2.4s
ARP = [0, 1, 2, 3, 2, 1, 0, 2]  # eighth-note pattern over voicing

tpos = 0.0
ci = 0
loop = 0
while tpos < DUR - 0.1:
    idx = ci % 4
    voicing = [NOTE[x] for x in CHORDS[idx]]
    # arpeggio, eighth notes
    for k, vi in enumerate(ARP):
        start = tpos + k * EIGHTH
        if start >= DUR:
            break
        amp = 0.30 if vi != 0 else 0.26
        music_box(voicing[vi], 1.8, amp, start)
    # melody on beats, softer, enters from second loop for arc
    if loop >= 1:
        for k, name in enumerate(MELODY[idx]):
            start = tpos + k * BEAT
            if start >= DUR:
                break
            music_box(NOTE[name], 2.4, 0.20, start)
    tpos += CHORD_LEN
    ci += 1
    if idx == 3:
        loop += 1

mix = mix[: N + SR * 2]

# simple feedback echo
delay = int(0.36 * SR)
echo = np.zeros_like(mix)
for k in range(1, 4):
    att = 0.22 ** k
    sh = delay * k
    echo[sh:] += mix[: len(mix) - sh] * att
mix = mix + echo

# one-pole lowpass to round the top
alpha = 0.28
out = np.empty_like(mix)
acc = 0.0
for i in range(0, len(mix), 4096):
    seg = mix[i:i + 4096]
    b = np.empty_like(seg)
    for j in range(len(seg)):
        acc += alpha * (seg[j] - acc)
        b[j] = acc
    out[i:i + 4096] = b
mix = out

# cut to exactly 35s (video length), fades: 1.2s in, 1.9s out
TOTAL = 35.0
mix = mix[: int(TOTAL * SR)].copy()
fade_in = int(1.2 * SR)
mix[:fade_in] *= np.linspace(0, 1, fade_in)
fade_out = int(1.9 * SR)
mix[-fade_out:] *= np.linspace(1, 0, fade_out) ** 1.5

# normalize to -6 dBFS peak
peak = np.max(np.abs(mix))
mix = mix / peak * (10 ** (-6 / 20))

os.makedirs("build_assets/music", exist_ok=True)

sr16 = SR // 2  # 22.05k is plenty for music box, halves wav size
# resample by simple decimation with pre-filter
import math
kernel = np.hanning(15)
kernel /= kernel.sum()
filt = np.convolve(mix, kernel, mode="same")
small = filt[::2]
data16 = (small * 32767).astype(np.int16)

import wave
with wave.open("build_assets/music/bgm_musicbox.wav", "wb") as f:
    f.setnchannels(1)
    f.setsampwidth(2)
    f.setframerate(sr16)
    f.writeframes(data16.tobytes())

print(
    "wrote bgm_musicbox.wav",
    f"{len(small)/sr16:.2f}s",
    "peak", float(np.max(np.abs(small))),
)
