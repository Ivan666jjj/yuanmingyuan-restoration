#!/usr/bin/env python3
"""Procedural ambient soundscape generator (no external samples, no generative AI).

NOTE (2026-12-28): superseded on the site by the happyshrimp-2.0 instrumental tracks in
scripts/audio/gen_bgm_happyshrimp.py (garden-day-v2.mp3 / garden-night-v2.mp3).
This script is kept as a non-AI fallback and still writes the v1 files below.

Outputs two seamless loops for the site:
  public/audio/garden-day.mp3   — wind, distant water, sparse birds, faint guqin / xiao
  public/audio/garden-night.mp3 — quieter wind & water, crickets, low xiao, a few guqin notes

Usage:  python3 scripts/audio/make_ambient.py [out_dir]
Requires numpy, scipy and ffmpeg (libmp3lame).

License: original procedural synthesis, released with the site under CC BY-SA 4.0.
"""
import os
import subprocess
import sys
import tempfile

import numpy as np
from scipy import signal

SR = 44100
DUR = 90.0          # synthesized length (s); loopified to DUR - LOOP_XFADE
LOOP_XFADE = 6.0


def rng(seed):
    return np.random.default_rng(seed)


def bp(x, lo, hi, order=2):
    lo = max(20.0, lo)
    hi = min(SR / 2 - 100.0, hi)
    sos = signal.butter(order, [lo, hi], btype="bandpass", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def lp(x, cutoff, order=2):
    sos = signal.butter(order, cutoff, btype="lowpass", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def slow_env(n, r, lo=0.03, hi=0.18, floor=0.35):
    """Smooth irregular LFO built from a few random-phase sines."""
    t = np.arange(n) / SR
    e = np.zeros(n)
    for _ in range(4):
        f = r.uniform(lo, hi)
        e += np.sin(2 * np.pi * f * t + r.uniform(0, 2 * np.pi))
    e = e / np.max(np.abs(e))
    return floor + (1 - floor) * (0.5 + 0.5 * e)


def wind(n, r):
    out = np.zeros((n, 2))
    shared = slow_env(n, r, 0.02, 0.1, 0.45)
    for ch in range(2):
        w = lp(r.standard_normal(n), 320, 2)
        w = bp(w, 40, 420, 2)
        w *= shared * slow_env(n, r, 0.05, 0.22, 0.5)
        # pine needles: very soft high rustle
        s = bp(r.standard_normal(n), 1800, 6500, 2)
        s *= slow_env(n, r, 0.04, 0.16, 0.25) ** 2
        out[:, ch] = w / (np.std(w) + 1e-9) * 0.050 + s / (np.std(s) + 1e-9) * 0.010
    return out


def water(n, r):
    out = np.zeros((n, 2))
    for ch in range(2):
        w = bp(r.standard_normal(n), 380, 1300, 2)
        # gentle lapping: slow + medium swells
        sw = slow_env(n, r, 0.08, 0.3, 0.35)
        w = w * sw
        w = lp(w, 1800, 1)
        out[:, ch] = w / (np.std(w) + 1e-9) * 0.020
    return out


def pan_gain(pan):
    a = (pan + 1) * np.pi / 4
    return np.cos(a), np.sin(a)


def add_stereo(buf, start, mono, pan=0.0):
    i0 = int(start * SR)
    if i0 >= len(buf):
        return
    seg = mono[: len(buf) - i0]
    gl, gr = pan_gain(pan)
    buf[i0 : i0 + len(seg), 0] += seg * gl
    buf[i0 : i0 + len(seg), 1] += seg * gr


def chirp(r, f0, dur, kind="up", level=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    if kind == "up":
        f = f0 * (1.0 + 0.28 * (t / dur) ** 0.8)
    elif kind == "down":
        f = f0 * (1.0 + 0.25 * (1 - (t / dur) ** 0.7))
    else:
        f = f0 * (1.0 + 0.12 * np.sin(np.pi * t / dur))
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = np.sin(np.pi * t / dur) ** 1.5
    y = (np.sin(ph) + 0.25 * np.sin(2 * ph)) * env
    return y * level


def birds(buf, r, n, count):
    t = 3.0
    for _ in range(count):
        t += r.uniform(5.0, 11.0)
        if t > n / SR - 8.0:
            break
        base = r.uniform(2400, 4200)
        pan = r.uniform(-0.7, 0.7)
        n_ch = r.integers(2, 5)
        tt = t
        for k in range(n_ch):
            d = r.uniform(0.06, 0.16)
            kind = r.choice(["up", "down", "arc"], p=[0.45, 0.25, 0.30])
            c = chirp(r, base * r.uniform(0.92, 1.08), d, kind, level=r.uniform(0.55, 1.0))
            add_stereo(buf, tt, c * 0.024, pan + r.uniform(-0.08, 0.08))
            tt += d + r.uniform(0.04, 0.11)


def crickets(buf, r, n, voices):
    accent = r.integers(0, len(voices))
    for vi in range(len(voices)):
        f = voices[vi]
        pan = r.uniform(-0.75, 0.75)
        t = r.uniform(0.0, 1.5)
        while t < n / SR - 1.0:
            # a short call: ~0.45 s of fast pulses, repeated
            dur = r.uniform(0.32, 0.55)
            m = int(dur * SR)
            tt = np.arange(m) / SR
            pulse_rate = r.uniform(23, 31)
            pulses = (0.5 + 0.5 * np.sin(2 * np.pi * pulse_rate * tt)) ** 3
            env = np.sin(np.pi * tt / dur) ** 0.6
            y = np.sin(2 * np.pi * f * tt) * pulses * env
            lvl = r.uniform(0.0022, 0.0038) * (1.7 if vi == accent else 1.0)
            add_stereo(buf, t, y * lvl, pan)
            t += r.uniform(1.0, 2.1)


def pluck(freq, dur, r, amp=0.05, glide_from=None):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = freq * (glide_from or 1.0)
    # slight portamento settling into pitch
    glide = f0 + (freq - f0) * np.minimum(1.0, t / 0.16) ** 0.7
    vibr = 1.0 + 0.0025 * np.sin(2 * np.pi * 4.6 * t) * np.minimum(1.0, t / 0.6)
    f = glide * vibr
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.zeros(n)
    for k in range(1, 10):
        if k * freq > 7000:
            break
        dec = 0.75 + 0.42 * k
        y += (1.0 / k ** 1.55) * np.exp(-dec * t) * np.sin(k * ph + r.uniform(0, 0.2))
    # finger thump + attack
    y += 0.12 * np.exp(-t / 0.018) * np.sin(2 * np.pi * 105 * t)
    y *= 1 - np.exp(-t / 0.004)
    tail = np.clip((dur - t) / 0.5, 0, 1)
    return y * tail * amp


def xiao(freq, dur, r, amp=0.03):
    n = int(dur * SR)
    t = np.arange(n) / SR
    vib_depth = 0.0045 * np.clip((t - 0.5) / 0.8, 0, 1)
    f = freq * (1.0 + vib_depth * np.sin(2 * np.pi * 4.8 * t + r.uniform(0, 6)))
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(ph) + 0.20 * np.exp(-t * 0.25) * np.sin(2 * ph) + 0.06 * np.sin(3 * ph)
    breath = bp(r.standard_normal(n), freq * 0.8, min(freq * 3.2, 7000), 2)
    breath = breath / (np.std(breath) + 1e-9)
    swell = 0.85 + 0.15 * np.sin(np.pi * t / dur)
    atk = np.clip(t / 0.45, 0, 1) ** 1.3
    rel = np.clip((dur - t) / 0.9, 0, 1) ** 1.4
    return amp * atk * rel * swell * (0.8 * tone + 0.14 * breath)


def reverb_stereo(x, r, decay=2.4, mix=0.35):
    n_ir = int(decay * SR)
    t = np.arange(n_ir) / SR
    ir_env = np.exp(-t * (6.2 / decay))
    out = np.zeros((len(x) + n_ir - 1, 2))
    for ch in range(2):
        ir = lp(r.standard_normal(n_ir), 3200, 2) * ir_env
        ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
        wet = signal.fftconvolve(x if x.ndim == 1 else x[:, ch], ir, mode="full")[: len(out)]
        dry = np.zeros(len(out))
        dry[: len(x)] = x if x.ndim == 1 else x[:, ch]
        out[:, ch] = dry + mix * wet
    return out[: len(x)]


def loopify(x, d):
    dn = int(d * SR)
    m = len(x) - dn
    out = x[:m].copy()
    t = np.linspace(0.0, 1.0, dn)[:, None]
    out[m - dn : m] = x[m - dn : m] * (1 - t) + x[:dn] * t
    return out


def normalize(x, rms_db=-23.5):
    rms = np.sqrt(np.mean(x ** 2)) + 1e-12
    x = x * (10 ** (rms_db / 20) / rms)
    peak = np.max(np.abs(x))
    if peak > 0.89:
        x = x * (0.89 / peak)
    return x


def make_day():
    r = rng(20261220)
    n = int(DUR * SR)
    mix = wind(n, r) + water(n, r)

    amb_birds = np.zeros((n, 2))
    birds(amb_birds, r, n, 8)
    amb_birds = reverb_stereo(amb_birds, r, 1.6, 0.45)
    mix += amb_birds

    mel = np.zeros((n, 2))
    # sparse guqin, D pentatonic
    notes = [
        (5.5, 146.83, 0.045, None), (10.0, 220.0, 0.038, 0.97), (12.2, 185.0, 0.034, None),
        (22.5, 293.66, 0.036, None), (25.0, 246.94, 0.030, 0.98),
        (36.0, 164.81, 0.042, None), (39.2, 220.0, 0.032, None),
        (49.5, 146.83, 0.045, 0.96), (52.0, 185.0, 0.034, None), (54.0, 246.94, 0.028, 0.98),
        (64.0, 293.66, 0.034, None), (66.5, 220.0, 0.030, None),
        (76.0, 146.83, 0.040, None),
    ]
    for ts, f, a, gl in notes:
        p = pluck(f, 6.5, r, amp=a, glide_from=gl)
        add_stereo(mel, ts, p, r.uniform(-0.25, 0.25))
    # a couple of very soft xiao phrases
    xiao_notes = [(31.0, 293.66, 3.6, 0.020), (33.8, 329.63, 4.2, 0.018),
                  (60.0, 246.94, 3.8, 0.020), (62.8, 293.66, 4.5, 0.018)]
    for ts, f, d, a in xiao_notes:
        add_stereo(mel, ts, xiao(f, d, r, amp=a), r.uniform(-0.2, 0.2))
    mel = reverb_stereo(mel, r, 2.8, 0.42)
    mix += mel
    mix = loopify(mix, LOOP_XFADE)
    return normalize(mix, rms_db=-24.0)


def make_night():
    r = rng(20261221)
    n = int(DUR * SR)
    mix = wind(n, r) * 0.85 + water(n, r) * 1.05
    crik = np.zeros((n, 2))
    crickets(crik, r, n, [4380, 4720, 5050, 4480])
    crik = reverb_stereo(crik, r, 1.4, 0.35)
    mix += crik

    mel = np.zeros((n, 2))
    # low xiao, longer phrases
    xiao_notes = [(6.0, 246.94, 4.6, 0.030), (9.8, 293.66, 5.0, 0.028), (14.2, 220.0, 4.2, 0.026),
                  (25.0, 329.63, 4.8, 0.028), (28.6, 293.66, 5.2, 0.026), (33.2, 246.94, 4.4, 0.024),
                  (45.0, 220.0, 5.0, 0.028), (49.0, 246.94, 4.8, 0.026),
                  (61.0, 293.66, 4.6, 0.026), (64.6, 329.63, 5.0, 0.024), (68.8, 246.94, 4.6, 0.024),
                  (78.0, 220.0, 4.2, 0.024)]
    for ts, f, d, a in xiao_notes:
        add_stereo(mel, ts, xiao(f, d, r, amp=a), r.uniform(-0.22, 0.22))
    # a few very low guqin notes
    for ts, f, a in [(17.5, 110.0, 0.040), (38.0, 146.83, 0.036), (55.5, 110.0, 0.038), (73.0, 146.83, 0.034)]:
        add_stereo(mel, ts, pluck(f, 7.0, r, amp=a), r.uniform(-0.2, 0.2))
    mel = reverb_stereo(mel, r, 3.2, 0.48)
    mix += mel
    mix = loopify(mix, LOOP_XFADE)
    return normalize(mix, rms_db=-25.0)


def encode(mix, mp3_path):
    peak = np.max(np.abs(mix))
    pcm = np.clip(mix / max(1.0, peak / 0.98), -1.0, 1.0)
    pcm = (pcm * 32767.0).astype(np.int16)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        wav = f.name
    try:
        import wave
        with wave.open(wav, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
        os.makedirs(os.path.dirname(mp3_path), exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav,
                        "-codec:a", "libmp3lame", "-b:a", "112k", mp3_path], check=True)
    finally:
        try:
            os.remove(wav)
        except OSError:
            pass
    dur = len(mix) / SR
    print(f"{mp3_path}: {dur:.1f}s  {os.path.getsize(mp3_path)/1e6:.2f} MB  peak {np.max(np.abs(mix)):.3f} rms {20*np.log10(np.sqrt(np.mean(mix**2))):.1f} dBFS")


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..", "public", "audio")
    encode(make_day(), os.path.join(out_dir, "garden-day.mp3"))
    encode(make_night(), os.path.join(out_dir, "garden-night.mp3"))


if __name__ == "__main__":
    main()
