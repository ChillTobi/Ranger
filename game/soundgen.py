"""Every sound of the game, built from noise and sine waves. Nothing is recorded: the first start
writes the finished sounds as WAV files into Ranger/cache/sounds_<hash>, later starts read them."""
import hashlib
import json
import math
import os
import shutil
import wave
import zlib

import numpy as np

SR = 44100
TAU = 2.0 * math.pi


# ====================================================================== tools
def secs(seconds):
    return int(round(seconds * SR))


def times(n):
    return np.arange(n) / SR


def rms(x):
    return float(np.sqrt(np.mean(np.square(x)))) or 1e-9


def _edge(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def spectral(x, gain, pad=0):
    """Multiply the spectrum of x by gain(frequencies)."""
    n = len(x) + pad
    spec = np.fft.rfft(x, n)
    return np.fft.irfft(spec * gain(np.fft.rfftfreq(n, 1.0 / SR)), n)


def band_gain(f, lo, hi, soft=0.4, slope=0.0):
    """1 between lo and hi with soft edges (in octaves); slope tilts it (dB per octave)."""
    f = np.maximum(f, 1.0)
    g = _edge(np.log2(f / lo) / soft + 0.5)
    if hi < SR * 0.5:
        g = g * _edge(np.log2(hi / f) / soft + 0.5)
    if slope:
        g = g * (f / 1000.0) ** (slope / 6.0206)
    return g


def hiss(rng, n, lo, hi, slope=0.0, soft=0.4):
    """Noise between two frequencies, with an even strength of 1. It repeats without a seam."""
    x = spectral(rng.standard_normal(n), lambda f: band_gain(f, lo, hi, soft, slope))
    return x / rms(x)


def strike(n, tau, attack=0.0015):
    """Loud at once, then dying away."""
    t = times(n)
    return (1.0 - np.exp(-t / attack)) * np.exp(-t / tau)


def swell(n, peak=0.5, power=1.0):
    """Rising to a top and falling again; peak says where (0 .. 1) the top lies."""
    u = (np.arange(n) + 0.5) / n
    u = u ** (math.log(0.5) / math.log(peak))
    return np.sin(np.pi * u) ** power


def grains(rng, n, count, t0, t1, tau_lo, tau_hi):
    """Many tiny bursts: the shape of rustling, crunching and crackling."""
    env = np.zeros(n)
    for _ in range(count):
        a = secs(rng.uniform(t0, t1))
        tau = rng.uniform(tau_lo, tau_hi)
        m = min(n - a, secs(tau * 6.0))
        if m > 0:
            env[a:a + m] += rng.uniform(0.35, 1.0) * np.exp(-times(m) / tau)
    return env


def glide(f0, f1, n, curve=1.0):
    """A sine tone whose pitch moves from f0 to f1."""
    u = (np.arange(n) / max(n - 1, 1)) ** curve
    return np.sin(TAU * np.cumsum(f0 * (f1 / f0) ** u) / SR)


def ring(rng, n, freqs, taus, amps, beat=0.0):
    """Something hard that was struck: a few tones, each dying away at its own rate."""
    t = times(n)
    out = np.zeros(n)
    for f, tau, a in zip(freqs, taus, amps):
        ph = rng.uniform(0.0, TAU)
        out += a * np.sin(TAU * f * t + ph) * np.exp(-t / tau)
        if beat:
            out += a * 0.6 * np.sin(TAU * f * (1.0 + beat) * t + ph * 1.7) * np.exp(-t / (tau * 0.9))
    return out * (1.0 - np.exp(-t / 0.0005))


def put(out, part, at=0.0, gain=1.0):
    a = secs(at)
    m = min(len(part), len(out) - a)
    if m > 0:
        out[a:a + m] += part[:m] * gain


def put_round(out, part, at, gain=1.0):
    """Like put, but what runs past the end comes back in at the start (for loops)."""
    idx = (secs(at) + np.arange(len(part))) % len(out)
    out[idx] += part * gain


def ends(x, a=0.0003, r=0.012):
    """Short fades so nothing starts or stops with a click (the start stays sharp: a blow is a blow)."""
    x = np.array(x, dtype=np.float64)
    na = min(secs(a), len(x) // 2)
    nr = min(secs(r), len(x) // 2)
    x[:na] *= np.linspace(0.0, 1.0, na)
    x[len(x) - nr:] *= np.linspace(1.0, 0.0, nr)
    return x


def top(x, peak=0.92):
    return x * (peak / max(float(np.max(np.abs(x))), 1e-9))


def convolve(x, ir):
    n = len(x) + len(ir) - 1
    return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ir, n), n)


def far(rng, x, wet=0.22, tail=0.55):
    """Push a call into the distance: echoes from the trunks and a soft tail behind it."""
    n = secs(tail)
    ir = hiss(rng, n, 350.0, 4200.0, -3.0) * np.exp(-times(n) / (tail * 0.28))
    ir[:secs(0.018)] = 0.0
    ir /= math.sqrt(float(np.sum(ir * ir)))
    y = convolve(x, ir)
    out = np.zeros(len(y))
    out[:len(x)] = x
    out += y * wet
    dull = spectral(x, lambda f: band_gain(f, 250.0, 3500.0))
    for delay, g in ((0.061, 0.5), (0.113, 0.32), (0.187, 0.2)):
        put(out, dull, delay, g * wet * 1.6)
    return out


def _slow(rng, n, cycles, power=0.7):
    """A slow, restless rise and fall between 0 and 1 that repeats without a seam."""
    t = np.arange(n) / n
    s = np.zeros(n)
    for k in cycles:
        s += np.sin(TAU * (k * t + rng.random())) / k ** power
    s -= s.min()
    return s / s.max()


def k_weight(f):
    """How much the ear makes of each frequency, after the loudness meters of broadcasting
    (ITU-R BS.1770): the bass counts fully, the highs a little more, rumble below 40 Hz less."""
    z = np.exp(-1j * TAU * np.asarray(f, dtype=np.float64) / SR)

    def biquad(b0, b1, b2, a1, a2):
        return (b0 + b1 * z + b2 * z * z) / (1.0 + a1 * z + a2 * z * z)

    k = math.tan(math.pi * 1681.9744509555319 / SR)
    q = 0.7071752369554193
    vh = 10.0 ** (3.99984385397 / 20.0)
    vb = vh ** 0.499666774155
    a0 = 1.0 + k / q + k * k
    shelf = biquad((vh + vb * k / q + k * k) / a0, 2.0 * (k * k - vh) / a0, (vh - vb * k / q + k * k) / a0,
                   2.0 * (k * k - 1.0) / a0, (1.0 - k / q + k * k) / a0)
    k = math.tan(math.pi * 38.13547087613982 / SR)
    q = 0.5003270373253953
    a0 = 1.0 + k / q + k * k
    high = biquad(1.0, -2.0, 1.0, 2.0 * (k * k - 1.0) / a0, (1.0 - k / q + k * k) / a0)
    return np.abs(shelf * high)


def loudness(x, loop=False):
    """How loud a sound is to the ear, in dB below full scale: the loudest tenth of a second of a
    one-shot, the average of a loop. A sine of 1 kHz at full scale reads about -3. The two sides of
    a stereo sound add up, as the broadcasting standard has it."""
    chans = x if x.ndim == 2 else x[None, :]
    power = np.zeros(chans.shape[1])
    for ch in chans:
        power += np.square(spectral(ch, k_weight))
    if loop:
        level = float(power.mean())
    else:
        w = min(secs(0.1), len(power))
        c = np.cumsum(np.concatenate(([0.0], power)))
        level = float(np.max(c[w:] - c[:-w]) / w)
    return 10.0 * math.log10(level + 1e-12) - 0.691


# ====================================================================== feet
def _press(rng, n, lo, hi, attack, tau, at=0.0):
    """The weight of a foot coming down: a dull push of noise, no tone in it (a sine here sounds
    like a little drum)."""
    m = n - secs(at)
    t = times(m)
    part = hiss(rng, m, lo, hi, -3.0, 0.7) * (1.0 - np.exp(-t / attack)) * np.exp(-t / tau)
    out = np.zeros(n)
    put(out, part, at)
    return out


def _crunch(rng, n, count, t0, t1, lo, hi, slope=-3.0, tau=(0.002, 0.008)):
    """Grass blades, leaves and twigs giving way under the sole: many tiny bursts of bright noise."""
    return hiss(rng, n, lo, hi, slope) * grains(rng, n, count, t0, t1, tau[0], tau[1])


def step_grass(rng, i):
    """A boot on grass and forest floor: the heel, the sole rolling over, the toe pushing off,
    and what rustles and cracks under it all the while."""
    n = secs(0.36)
    roll = rng.uniform(0.085, 0.125)                  # heel to toe
    out = _press(rng, n, 70.0, 420.0, 0.004, 0.030) * 0.55
    out += _press(rng, n, 110.0, 900.0, 0.006, 0.026, roll) * 0.30
    out += _crunch(rng, n, int(rng.integers(10, 16)), 0.0, 0.07, 700.0, 6500.0) * 0.44
    out += _crunch(rng, n, int(rng.integers(7, 12)), roll - 0.01, roll + 0.14, 900.0, 7500.0) * 0.33
    if rng.random() < 0.45:                           # now and then a twig
        put(out, hiss(rng, secs(0.03), 1800.0, 9000.0) * strike(secs(0.03), 0.003, 0.0003),
            rng.uniform(0.01, roll + 0.05), 0.35)
    m = secs(0.22)
    put(out, hiss(rng, m, 2500.0, 10000.0, -2.0) * swell(m, 0.3, 1.5), 0.01, 0.05)     # the blades swish back
    return out


def step_grass_soft(rng, i):
    """Sneaking: the foot is set down slowly, the outer edge first, and the weight follows. No heel
    strike; a long, low rustle and the soft give of the ground."""
    n = secs(0.50)
    m = secs(rng.uniform(0.20, 0.28))
    out = np.zeros(n)
    put(out, hiss(rng, m, 100.0, 500.0, -3.0, 0.8) * swell(m, 0.55, 1.2), 0.02, 0.16)
    out += _crunch(rng, n, int(rng.integers(10, 15)), 0.03, 0.40, 900.0, 5500.0, -4.0, (0.002, 0.009)) * 0.50
    k = secs(0.34)
    put(out, hiss(rng, k, 1800.0, 7000.0, -4.0) * swell(k, 0.5, 2.0), 0.04, 0.035)
    return out


def step_stone(rng, i):
    """A leather boot on the tower's flags: a short heel click and the toe after it, a little grit
    scraped under the sole, and the room giving back a whisper of it. Nothing rings: stone set in
    a floor does not sound like a struck block."""
    n = secs(0.34)
    t = times(n)
    roll = rng.uniform(0.07, 0.10)
    out = _press(rng, n, 90.0, 650.0, 0.0008, 0.011) * 0.65
    out += hiss(rng, n, 500.0, 5500.0, -2.0) * strike(n, 0.0035, 0.0004) * 0.55
    out += _press(rng, n, 120.0, 900.0, 0.0012, 0.009, roll) * 0.35
    put(out, hiss(rng, secs(0.02), 700.0, 6000.0, -2.0) * strike(secs(0.02), 0.003, 0.0004), roll, 0.30)
    m = secs(rng.uniform(0.04, 0.07))
    put(out, hiss(rng, m, 1500.0, 8000.0) * swell(m, 0.4), roll + 0.005, 0.07)          # the sole scuffs
    out += _crunch(rng, n, 4, 0.0, roll + 0.05, 2500.0, 9000.0, 0.0, (0.0015, 0.004)) * 0.10
    out += hiss(rng, n, 400.0, 3000.0, -3.0) * (1.0 - np.exp(-t / 0.004)) * np.exp(-t / 0.06) * 0.05
    return out


def step_stone_soft(rng, i):
    """Sneaking on stone: the sole is laid down flat and quiet, a soft pad and a faint scrape."""
    n = secs(0.40)
    out = _press(rng, n, 120.0, 800.0, 0.010, 0.030) * 0.40
    out += _press(rng, n, 150.0, 900.0, 0.012, 0.025, rng.uniform(0.11, 0.16)) * 0.22
    m = secs(rng.uniform(0.12, 0.18))
    put(out, hiss(rng, m, 1200.0, 6000.0, -3.0) * swell(m, 0.5, 1.5), 0.02, 0.09)
    out += _crunch(rng, n, 3, 0.02, 0.2, 2500.0, 8000.0, -3.0, (0.0015, 0.004)) * 0.05
    return out


def step_water_soft(rng, i):
    """Wading slowly: the leg pushes through instead of splashing in; a low slosh and a few bubbles."""
    n = secs(0.6)
    m = secs(rng.uniform(0.28, 0.40))
    out = np.zeros(n)
    put(out, hiss(rng, m, 80.0, 600.0, -3.0) * swell(m, 0.45, 1.2), 0.0, 0.8)
    put(out, hiss(rng, m, 600.0, 3500.0, -6.0) * swell(m, 0.5, 2.0), 0.03, 0.18)
    for _ in range(int(rng.integers(2, 5))):
        k = secs(rng.uniform(0.025, 0.05))
        f = rng.uniform(400.0, 900.0)
        put(out, glide(f, f * rng.uniform(1.2, 1.5), k) * swell(k, 0.4), rng.uniform(0.08, 0.40),
            rng.uniform(0.05, 0.12))
    return out


def step_water(rng, i):
    n = secs(0.5)
    t = times(n)
    out = hiss(rng, n, 300.0, 6500.0, -3.0) * (1.0 - np.exp(-t / 0.012)) * np.exp(-t / 0.10)
    out += hiss(rng, n, 70.0, 380.0) * strike(n, 0.05) * 0.6
    for _ in range(int(rng.integers(4, 8))):
        m = secs(rng.uniform(0.03, 0.07))
        f = rng.uniform(450.0, 1300.0)
        put(out, glide(f, f * rng.uniform(1.3, 1.9), m) * swell(m, 0.4), rng.uniform(0.03, 0.32),
            rng.uniform(0.10, 0.30))
    return out


def land(rng, i):
    n = secs(0.42)
    t = times(n)
    out = glide(98.0, 44.0, n, 0.4) * np.exp(-t / 0.07)
    out += hiss(rng, n, 45.0, 480.0) * strike(n, 0.05) * 0.9
    out += hiss(rng, n, 900.0, 5000.0, -2.0) * grains(rng, n, 9, 0.0, 0.16, 0.005, 0.014) * 0.16
    return out


def jump(rng, i):
    n = secs(0.22)
    out = hiss(rng, n, 650.0, 4200.0, -2.0) * swell(n, 0.3, 1.5) * 0.5
    out += hiss(rng, n, 70.0, 320.0) * strike(n, 0.04) * 0.7
    return out


# ====================================================================== blows
def _rush(rng, dur, f_start, f_top, f_end, body=0.0, peak=0.55):
    """Air rushing past: its pitch moves to f_top at the loudest moment and on to f_end."""
    n = secs(dur)
    u = (np.arange(n) + 0.5) / n
    centre = (f_start * (f_top / f_start) ** _edge(u / peak)
              * (f_end / f_top) ** _edge((u - peak) / (1.0 - peak)))
    lo = min(f_start, f_top, f_end)
    hi = max(f_start, f_top, f_end)
    out = np.zeros(n)
    for c in np.geomspace(lo * 0.6, hi * 1.8, 11):
        out += hiss(rng, n, c / 1.22, c * 1.22, soft=0.3) * np.exp(-0.5 * (np.log2(c / centre) / 0.42) ** 2)
    out *= swell(n, peak, 1.6)
    if body:
        out += hiss(rng, n, 80.0, 320.0) * swell(n, peak, 1.2) * body
    return out


def swing_light(rng, i):
    return _rush(rng, 0.24 + 0.03 * rng.random(), 700.0, 3400.0, 1500.0)


def swing_heavy(rng, i):
    return _rush(rng, 0.40 + 0.04 * rng.random(), 260.0, 1500.0, 600.0, 0.5)


def whirl(rng, i):
    """A sling going round once over the head: a low rush that swells as the pouch comes past and fades
    as it goes, with the cords' quick flutter in it."""
    n = secs(0.36)
    out = _rush(rng, 0.36, 300.0 + 40.0 * rng.random(), 1250.0 + 150.0 * rng.random(), 420.0, 0.35, 0.5)
    t = times(n)
    out *= 0.82 + 0.18 * np.sin(TAU * (38.0 + 6.0 * rng.random()) * t)        # (the cords flutter)
    return out


def arrow_pass(rng, i):
    return _rush(rng, 0.28, 5200.0, 3800.0, 1600.0, 0.0, 0.35)


def hit_flesh(rng, i):
    n = secs(0.26)
    t = times(n)
    out = glide(175.0 + 25.0 * rng.random(), 52.0, n, 0.35) * np.exp(-t / 0.045)
    out += hiss(rng, n, 650.0, 3800.0) * strike(n, 0.012, 0.0008) * 0.75
    out += hiss(rng, n, 85.0, 620.0) * strike(n, 0.036) * 0.85
    out += hiss(rng, n, 2400.0, 7500.0) * grains(rng, n, 5, 0.003, 0.05, 0.003, 0.006) * 0.10
    return out


def hit_wood(rng, i):
    n = secs(0.32)
    base = rng.uniform(150.0, 215.0)
    out = ring(rng, n, [base * r for r in (1.0, 2.32, 3.86, 6.1, 9.3)], (0.075, 0.05, 0.03, 0.02, 0.012),
               (1.0, 0.7, 0.5, 0.33, 0.22))
    out += hiss(rng, n, 1700.0, 9000.0) * strike(n, 0.004, 0.0005) * 0.9
    out += hiss(rng, n, 450.0, 3000.0) * strike(n, 0.02) * 0.5
    return out


def hit_stone(rng, i):
    n = secs(0.36)
    k = rng.uniform(0.92, 1.08)
    out = ring(rng, n, [f * k for f in (2100.0, 3350.0, 4800.0, 6400.0, 8300.0)], (0.09, 0.07, 0.05, 0.035, 0.025),
               (0.8, 1.0, 0.7, 0.5, 0.3))
    out += ring(rng, n, (420.0 * k, 980.0 * k), (0.02, 0.012), (0.7, 0.5))
    out += hiss(rng, n, 3000.0, 12000.0) * strike(n, 0.003, 0.0004) * 1.2
    out += hiss(rng, n, 1500.0, 6000.0) * grains(rng, n, 6, 0.01, 0.12, 0.004, 0.007) * 0.15
    return out


def hit_ground(rng, i):
    n = secs(0.30)
    t = times(n)
    out = hiss(rng, n, 50.0, 300.0) * strike(n, 0.04)
    out += np.sin(TAU * 60.0 * t) * np.exp(-t / 0.05) * 0.7
    out += hiss(rng, n, 1000.0, 5000.0, -2.0) * grains(rng, n, 12, 0.01, 0.18, 0.005, 0.01) * 0.2
    return out


def punch(rng, i):
    n = secs(0.20)
    out = hiss(rng, n, 80.0, 500.0) * strike(n, 0.03)
    out += ring(rng, n, (140.0, 260.0), (0.04, 0.025), (1.0, 0.6)) * 0.8
    out += hiss(rng, n, 600.0, 2500.0) * strike(n, 0.008) * 0.3
    return out


def clang(rng, i):
    n = secs(0.95)
    base = rng.uniform(540.0, 760.0)
    ratios = (1.0, 1.52, 2.11, 2.74, 3.37, 4.23, 5.08, 6.35, 7.9)
    freqs = [base * r * (1.0 + rng.normal(0.0, 0.012)) for r in ratios]
    taus = [0.40 / (1.0 + 0.5 * k) for k in range(len(ratios))]
    amps = [1.0 / (1.0 + 0.3 * k) for k in range(len(ratios))]
    out = ring(rng, n, freqs, taus, amps, beat=0.004)
    out += hiss(rng, n, 2400.0, 12000.0) * strike(n, 0.004, 0.0004) * 2.2
    m = secs(0.09)
    put(out, hiss(rng, m, 3000.0, 9000.0) * swell(m, 0.35), 0.0, 0.5)             # the blades slide
    return out


def hurt(rng, i):
    n = secs(0.36)
    t = times(n)
    out = glide(135.0, 48.0, n, 0.35) * np.exp(-t / 0.06)
    out += hiss(rng, n, 600.0, 3200.0) * strike(n, 0.012, 0.0008) * 0.6
    out += hiss(rng, n, 80.0, 500.0) * strike(n, 0.04) * 0.8
    m = secs(0.17)
    breath = spectral(rng.standard_normal(m), lambda f: band_gain(f, 450.0, 2900.0)
                      * (0.4 + np.exp(-0.5 * (np.log2(np.maximum(f, 1.0) / 820.0) / 0.3) ** 2)
                         + 0.7 * np.exp(-0.5 * (np.log2(np.maximum(f, 1.0) / 1450.0) / 0.25) ** 2)))
    put(out, breath / rms(breath) * swell(m, 0.25), 0.03, 0.30)
    return out


def body_fall(rng, i):
    n = secs(0.62)
    out = np.zeros(n)
    for at, g in ((0.0, 1.0), (0.17 + 0.04 * rng.random(), 0.6)):
        m = secs(0.3)
        t = times(m)
        thud = hiss(rng, m, 40.0, 260.0) * strike(m, 0.06) + np.sin(TAU * 52.0 * t) * np.exp(-t / 0.08)
        thud += hiss(rng, m, 300.0, 1800.0) * strike(m, 0.02) * 0.35
        put(out, thud, at, g)
    out += hiss(rng, n, 900.0, 4500.0, -2.0) * grains(rng, n, 14, 0.0, 0.32, 0.006, 0.016) * 0.14
    return out


# ====================================================================== bow and arrows
def _creak(rng, dur, r0, r1, freqs, taus, amps):
    """Wood or sinew under strain: a run of small cracks that come faster and faster."""
    n = secs(dur)
    imp = np.zeros(n)
    at = 0.004
    while at < dur - 0.02:
        imp[secs(at)] = rng.uniform(0.35, 1.0) * (1.0 if rng.random() < 0.5 else -1.0)
        at += rng.uniform(0.6, 1.4) / (r0 + (r1 - r0) * at / dur)
    return convolve(imp, ring(rng, secs(0.07), freqs, taus, amps))[:n]


def bow_draw(rng, i):
    n = secs(0.85)
    u = np.arange(n) / n
    out = _creak(rng, 0.85, 24.0, 58.0, (430.0, 880.0, 1620.0), (0.012, 0.008, 0.005), (1.0, 0.7, 0.4))
    out *= 0.3 + 0.7 * u ** 0.7
    out += hiss(rng, n, 900.0, 3600.0, -2.0) * swell(n, 0.6) * 0.05
    return out


def bow_shot(rng, i):
    n = secs(0.5)
    t = times(n)
    f0 = rng.uniform(92.0, 108.0)
    ph = TAU * np.cumsum(f0 * (1.0 + 0.5 * np.exp(-t / 0.010))) / SR
    out = np.zeros(n)
    for k in range(1, 8):
        out += np.sin(k * ph + rng.uniform(0.0, TAU)) * np.exp(-t / (0.20 / k ** 0.8)) / k ** 0.9
    out *= (1.0 + 0.3 * np.sin(TAU * 47.0 * t) * np.exp(-t / 0.1)) * (1.0 - np.exp(-t / 0.0008))
    out += hiss(rng, n, 900.0, 6000.0) * strike(n, 0.006, 0.0005) * 1.2          # the string slaps the bracer
    m = secs(0.15)
    put(out, hiss(rng, m, 1500.0, 7000.0, -2.0) * swell(m, 0.2, 1.3), 0.0, 0.45)  # the arrow leaves
    return out


def arrow_wood(rng, i):
    n = secs(0.36)
    t = times(n)
    base = rng.uniform(260.0, 340.0)
    out = ring(rng, n, [base * r for r in (1.0, 2.32, 3.86, 6.1)], (0.05, 0.034, 0.02, 0.012), (1.0, 0.7, 0.5, 0.3))
    out += hiss(rng, n, 1800.0, 9000.0) * strike(n, 0.003, 0.0005) * 0.9
    out += np.sin(TAU * 310.0 * t) * np.sin(TAU * 24.0 * t) ** 2 * np.exp(-t / 0.12) * 0.14   # the shaft quivers
    return out


def arrow_ground(rng, i):
    n = secs(0.22)
    out = hiss(rng, n, 80.0, 500.0) * strike(n, 0.025)
    out += hiss(rng, n, 1000.0, 5000.0, -2.0) * grains(rng, n, 8, 0.004, 0.11, 0.004, 0.009) * 0.22
    return out


def arrow_stone(rng, i):
    n = secs(0.36)
    out = hiss(rng, n, 3000.0, 11000.0) * strike(n, 0.003, 0.0004)
    out += ring(rng, n, (4200.0, 6100.0), (0.02, 0.014), (0.7, 0.5))
    for at, g in ((0.085, 0.55), (0.155, 0.35), (0.205, 0.22)):                  # the shaft clatters down
        m = secs(0.05)
        put(out, ring(rng, m, (900.0 * rng.uniform(0.9, 1.2), 1900.0), (0.010, 0.007), (1.0, 0.6)), at, g)
    return out


def arrow_flesh(rng, i):
    n = secs(0.20)
    t = times(n)
    out = hiss(rng, n, 100.0, 700.0) * strike(n, 0.02)
    out += glide(200.0, 90.0, n, 0.4) * np.exp(-t / 0.03) * 0.8
    out += hiss(rng, n, 2000.0, 7000.0) * grains(rng, n, 4, 0.002, 0.04, 0.003, 0.006) * 0.12
    return out


# ====================================================================== things and water
def splash(rng, i):
    n = secs(0.8)
    t = times(n)
    wash = hiss(rng, n, 250.0, 8000.0, -2.0)
    out = wash * (1.0 - np.exp(-t / 0.02)) * np.exp(-t / 0.22)
    put(out, hiss(rng, n, 400.0, 7000.0, -2.0) * (1.0 - np.exp(-t / 0.02)) * np.exp(-t / 0.16), 0.13, 0.5)
    out += glide(220.0, 90.0, n, 0.3) * np.exp(-t / 0.06) * 0.9
    for _ in range(int(rng.integers(6, 11))):
        m = secs(rng.uniform(0.03, 0.06))
        f = rng.uniform(350.0, 1100.0)
        put(out, glide(f, f * 1.5, m) * swell(m, 0.4), rng.uniform(0.1, 0.6), rng.uniform(0.10, 0.30))
    return out


def skip(rng, i):
    """A flat stone skipping off still water: a short wet slap, and the little rising plip of the
    bubble it leaves behind."""
    n = secs(0.28)
    t = times(n)
    out = hiss(rng, n, 700.0, 6000.0, -2.0) * strike(n, 0.012, 0.001) * 0.55
    out += glide(260.0, 140.0, n, 0.4) * np.exp(-t / 0.018) * 0.45
    m = secs(rng.uniform(0.045, 0.07))
    f = rng.uniform(650.0, 950.0)
    put(out, glide(f, f * rng.uniform(1.8, 2.3), m, 0.7) * swell(m, 0.3), rng.uniform(0.015, 0.03), 0.6)
    m = secs(0.035)
    put(out, glide(f * 1.3, f * 2.4, m) * swell(m, 0.4), rng.uniform(0.07, 0.11), 0.2)
    return out


def pickup(rng, i):
    n = secs(0.20)
    out = hiss(rng, n, 1000.0, 5500.0, -2.0) * grains(rng, n, 8, 0.0, 0.11, 0.005, 0.012) * 0.6
    out += hiss(rng, n, 100.0, 500.0) * strike(n, 0.02) * 0.5
    put(out, ring(rng, secs(0.04), (1800.0, 3100.0), (0.006, 0.004), (1.0, 0.5)), 0.012, 0.35)
    return out


def coins(rng, i):
    n = secs(0.62)
    out = np.zeros(n)
    for _ in range(int(rng.integers(6, 9))):
        f = rng.uniform(3200.0, 5200.0)
        m = secs(0.3)
        put(out, ring(rng, m, (f, f * 1.59, f * 2.31), (0.09, 0.06, 0.04), (1.0, 0.6, 0.35)), rng.uniform(0.0, 0.3),
            rng.uniform(0.4, 1.0))
    return out


def eat(rng, i):
    n = secs(0.62)
    out = np.zeros(n)
    for at in (0.0, 0.21, 0.43):
        m = secs(0.12)
        bite = hiss(rng, m, 600.0, 5000.0, -2.0) * grains(rng, m, 10, 0.0, 0.08, 0.003, 0.008)
        bite += hiss(rng, m, 150.0, 600.0) * swell(m, 0.3) * 0.3
        put(out, bite, at + rng.uniform(0.0, 0.03))
    return out


def drink(rng, i):
    n = secs(0.78)
    out = np.zeros(n)
    for at in (0.0, 0.26, 0.52):
        m = secs(0.11)
        gulp = glide(300.0 * rng.uniform(0.9, 1.1), 170.0, m) * np.hanning(m)
        gulp += hiss(rng, m, 200.0, 900.0) * np.hanning(m) * 0.3
        put(out, gulp, at + 0.01)
    return out


def chest(rng, i):
    n = secs(0.78)
    out = np.zeros(n)
    put(out, _creak(rng, 0.45, 14.0, 38.0, (290.0, 640.0, 1380.0), (0.02, 0.012, 0.008), (1.0, 0.7, 0.4)), 0.0, 0.5)
    m = secs(0.3)
    knock = ring(rng, m, (120.0, 270.0, 560.0), (0.06, 0.04, 0.02), (1.0, 0.7, 0.4))
    knock += hiss(rng, m, 800.0, 5000.0) * strike(m, 0.004) * 0.5
    put(out, knock, 0.45)
    return out


def sizzle(rng, i):
    n = secs(1.3)
    u = np.arange(n) / n
    flick = np.clip(0.6 + 0.3 * hiss(rng, n, 3.0, 22.0), 0.0, 1.3)
    out = hiss(rng, n, 2500.0, 10000.0, -1.0) * flick * _edge(u / 0.08) * _edge((1.0 - u) / 0.45)
    out += hiss(rng, n, 1500.0, 6000.0) * grains(rng, n, 26, 0.0, 1.0, 0.002, 0.005) * 0.5
    return out


def glass_break(rng, i):
    """A bottle shattering: a sharp crack, then the bright tinkle of shards falling."""
    n = secs(0.9)
    t = times(n)
    out = hiss(rng, n, 2000.0, 11000.0, -1.0) * strike(n, 0.02, 0.0004) * 1.6
    out += ring(rng, n, (2900.0 + 100.0 * i, 4300.0, 6100.0, 7900.0), (0.05, 0.035, 0.025, 0.02), (0.5, 0.4, 0.3, 0.25))
    for k in range(14):
        at = rng.uniform(0.04, 0.6)
        m = secs(0.06)
        f = rng.uniform(3500.0, 9000.0)
        put(out, ring(rng, m, (f, f * 1.47), (0.012, 0.008), (1.0, 0.5)), at, rng.uniform(0.15, 0.45) * (1.0 - at))
    out += hiss(rng, n, 200.0, 1500.0) * strike(n, 0.04) * 0.5
    return out


def ignite(rng, i):
    """Oil catching fire: a soft, deep whoomp, and the roar of the flames rising out of it."""
    n = secs(1.3)
    t = times(n)
    u = np.arange(n) / n
    whoomp = hiss(rng, n, 50.0, 400.0) * (1.0 - np.exp(-t / 0.03)) * np.exp(-t / 0.25) * 1.4
    roar = hiss(rng, n, 300.0, 3500.0, -2.0) * swell(n, 0.25, 1.2) * 0.6
    roar *= 0.7 + 0.3 * hiss(rng, n, 5.0, 25.0)
    return (whoomp + roar) * _edge((1.0 - u) / 0.4)


def scream(rng, i):
    """Someone burning: a long, raw cry of pain, breaking at its height, then another, shorter."""
    out = np.zeros(secs(1.9))
    at = 0.0
    for k, (dur, top) in enumerate(((rng.uniform(0.75, 1.0), 1.0), (rng.uniform(0.4, 0.6), 0.85))):
        n = secs(dur)
        u = np.arange(n) / n
        f0 = rng.uniform(300.0, 360.0) * top
        f = f0 * (0.8 + 0.45 * np.sin(np.pi * np.minimum(1.0, u * 1.4)) ** 0.7)
        f *= 1.0 + 0.04 * np.sin(TAU * 7.0 * times(n)) + 0.03 * _wander(rng, n, 30.0, 1.0)
        src = _folds(f, 0.45)
        src = src * (1.0 - 0.35 * (np.floor(np.cumsum(f) / SR) % 2.0))          # the voice breaks, rough
        src += hiss(rng, n, 800.0, 6000.0, -2.0) * rms(src) * 0.45
        v = _tract(src, [(850.0, 110.0), (1250.0, 140.0), (2900.0, 220.0), (3800.0, 300.0)])
        env = _edge(u / 0.08) * _edge((1.0 - u) / 0.35)
        put(out, v * env, at, 1.0 - 0.2 * k)
        at += dur + rng.uniform(0.08, 0.18)
    return far(rng, out[:secs(at)], 0.18, 0.5)


def firework(rng, i):
    """A fireworks rocket bursting high up: a hard, round bang, its echo rolling off the hills, and after it
    the crackle of the stars."""
    n = secs(3.4)
    t = times(n)
    out = hiss(rng, n, 40.0, 300.0) * strike(n, 0.22, 0.002) * 2.0
    out += np.sin(TAU * np.cumsum(np.full(n, 58.0) * (0.8 + 0.2 * np.exp(-t / 0.2))) / SR) * np.exp(-t / 0.18) * 1.2
    out += hiss(rng, n, 400.0, 4000.0) * strike(n, 0.05, 0.0006) * 1.4
    out += hiss(rng, n, 30.0, 160.0) * swell(n, 0.10, 1.5) * np.exp(-t / 0.7) * 0.7          # the echo
    crackle = hiss(rng, n, 1500.0, 9000.0, -1.0) * grains(rng, n, 70 + 10 * i, 1.15, 2.6, 0.0015, 0.006)
    crackle += hiss(rng, n, 300.0, 2500.0) * grains(rng, n, 25, 1.2, 2.4, 0.004, 0.012) * 0.6
    out += crackle * 0.45
    return out


def rocket_launch(rng, i):
    """A rocket going up: a rushing hiss that rises in pitch, and a thin whistle in it, fading as it climbs
    away."""
    n = secs(2.8)
    t = times(n)
    u = np.arange(n) / n
    env = (1.0 - np.exp(-t / 0.03)) * np.exp(-t / 0.9)
    low = hiss(rng, n, 300.0, 2500.0, -1.0)
    high = hiss(rng, n, 1800.0, 9000.0, -1.0)
    rush = low * (1.0 - u) + high * u
    rush *= 0.75 + 0.25 * hiss(rng, n, 4.0, 30.0)                   # it sputters
    whistle = glide(1500.0 + 150.0 * i, 2600.0 + 200.0 * i, n, 0.7) * 0.18 * swell(n, 0.25)
    return (rush + whistle) * env


def rocket_fuse(rng, i):
    """A fuse burning down: spitting, crackling, hissing."""
    n = secs(2.6)
    u = np.arange(n) / n
    flick = np.clip(0.6 + 0.35 * hiss(rng, n, 3.0, 25.0), 0.0, 1.4)
    out = hiss(rng, n, 2500.0, 10000.0, -1.0) * flick * _edge(u / 0.03) * _edge((1.0 - u) / 0.05) * 0.7
    out += hiss(rng, n, 1500.0, 7000.0) * grains(rng, n, 60, 0.0, 2.55, 0.001, 0.004)
    return out


def blast(rng, i):
    """A powder bomb going off: a hard crack, a deep boom that rolls on, and earth and stones pattering
    down after it."""
    n = secs(2.6)
    t = times(n)
    out = hiss(rng, n, 30.0, 220.0) * strike(n, 0.38, 0.003) * 2.2
    out += np.sin(TAU * np.cumsum(np.full(n, 46.0) * (0.75 + 0.25 * np.exp(-t / 0.3))) / SR) * np.exp(-t / 0.28) * 1.4
    out += hiss(rng, n, 200.0, 2400.0) * strike(n, 0.09, 0.0008) * 1.6
    out += hiss(rng, n, 1800.0, 9000.0) * strike(n, 0.018, 0.0003) * 1.2           # the crack
    roll = hiss(rng, n, 25.0, 140.0) * swell(n, 0.12, 1.5) * np.exp(-t / 0.9) * 0.9   # it rolls round the hills
    out += roll
    out += hiss(rng, n, 900.0, 5000.0, -2.0) * grains(rng, n, 40, 0.25, 1.5, 0.004, 0.014) * 0.22
    return out


def whet(rng, i):
    """A stone drawn along a blade, three times."""
    n = secs(1.5)
    out = np.zeros(n)
    for k, at in enumerate((0.0, 0.48, 0.96)):
        m = secs(0.36)
        u = np.arange(m) / m
        stroke = hiss(rng, m, 2600.0, 9000.0, -1.0) * _edge(u / 0.10) * _edge((1.0 - u) / 0.30)
        stroke += ring(rng, m, (3100.0 + 160.0 * k, 5200.0), (0.12, 0.07), (0.22, 0.12)) * _edge(u / 0.05) * 0.5
        put(out, stroke, at, 0.9)
    return out


def ui_click(rng, i):
    n = secs(0.06)
    out = ring(rng, n, (1250.0, 2600.0), (0.012, 0.006), (1.0, 0.4))
    out += hiss(rng, n, 2000.0, 6000.0) * strike(n, 0.002, 0.0003) * 0.3
    return out


def ui_open(rng, i):
    n = secs(0.25)
    out = hiss(rng, n, 500.0, 3500.0, -2.0) * swell(n, 0.35) * (0.5 + grains(rng, n, 10, 0.0, 0.2, 0.006, 0.014))
    out += hiss(rng, n, 90.0, 400.0) * strike(n, 0.03) * 0.5
    return out


def drum(rng, i):
    n = secs(0.78)
    out = np.zeros(n)
    for at, g in ((0.0, 1.0), (0.19, 0.75)):
        m = secs(0.55)
        t = times(m)
        hit = glide(165.0, 78.0, m, 0.3) * np.exp(-t / 0.16)
        hit += glide(262.0, 124.0, m, 0.3) * np.exp(-t / 0.05) * 0.25
        hit += hiss(rng, m, 300.0, 2500.0) * strike(m, 0.012) * 0.5
        put(out, hit * (1.0 - np.exp(-t / 0.001)), at, g)
    return out


# ====================================================================== the lute
NOTE = {"D3": 146.83, "A3": 220.0, "D4": 293.66, "E4": 329.63, "F4": 349.23, "Fs4": 369.99, "A4": 440.0,
        "D5": 587.33, "G4": 392.0, "C5": 523.25, "E5": 659.25, "F5": 698.46}


def pluck(rng, freq, seconds, bright=0.5, ringing=2.6):
    """A plucked string: a burst of noise goes round and round and loses its edge each time."""
    period = SR / freq
    n_p = int(period)
    buf = rng.uniform(-1.0, 1.0, n_p)
    for _ in range(max(1, int((1.0 - bright) * 6))):
        buf = 0.5 * (buf + np.roll(buf, 1))
    buf -= buf.mean()
    damp = 0.1 ** (1.0 / (freq * ringing))
    want = secs(seconds)
    total = want + n_p
    out = np.empty(total)
    for a in range(0, total, n_p):
        m = min(n_p, total - a)
        out[a:a + m] = buf[:m]
        buf = damp * 0.5 * (buf + np.roll(buf, 1))
    # the string was a whole number of samples long: stretch the result to the exact pitch
    return np.interp(np.arange(want) * (n_p / period), np.arange(total), out)


def _tune(rng, notes, seconds):
    out = np.zeros(secs(seconds))
    for at, name, length, gain in notes:
        s = pluck(rng, NOTE[name], length)
        s *= np.minimum(1.0, (len(s) - np.arange(len(s))) / secs(0.08))           # let go of the string gently
        put(out, s, at, gain)
    return far(rng, out, 0.10, 0.5)


def lute_intro(rng, i):
    return _tune(rng, ((0.00, "D3", 2.2, 1.0), (0.36, "A3", 2.0, 0.8), (0.72, "D4", 1.8, 0.85),
                       (1.08, "F4", 1.6, 0.9), (1.50, "E4", 1.4, 0.8), (1.86, "D4", 2.2, 0.9),
                       (2.34, "A3", 2.4, 0.7), (2.36, "D3", 2.6, 0.8)), 5.2)


def lute_win(rng, i):
    return _tune(rng, ((0.00, "D4", 1.6, 0.9), (0.20, "Fs4", 1.6, 0.85), (0.40, "A4", 1.6, 0.9),
                       (0.64, "D5", 2.4, 1.0), (1.10, "D3", 3.0, 1.0), (1.125, "A3", 3.0, 0.8),
                       (1.15, "D4", 3.0, 0.8), (1.175, "Fs4", 3.0, 0.8), (1.20, "A4", 3.0, 0.7)), 4.4)


def flute_note(rng, freq, seconds):
    """One note of a wooden flute: a soft tone with a little breath in it, a slow tremble once it stands."""
    n = secs(seconds)
    t = times(n)
    vib = 1.0 + 0.006 * np.sin(TAU * 5.1 * t) * np.minimum(1.0, t / 0.3)
    ph = np.cumsum(TAU * freq * vib / SR)
    s = np.sin(ph) + 0.26 * np.sin(2.0 * ph) + 0.09 * np.sin(3.0 * ph)
    breath = np.convolve(rng.normal(0.0, 1.0, n), np.ones(7) / 7.0, mode="same") * 0.085
    env = np.minimum(1.0, t / 0.07) * np.clip((seconds - t) / 0.11, 0.0, 1.0)
    return (s + breath * (1.0 + np.exp(-t / 0.05) * 2.5)) * env


def flute(rng, i):
    """A few bars on a shepherd's flute, in the evening by the fire."""
    tunes = (
        (("A4", 0.55), ("C5", 0.30), ("D5", 0.85), ("C5", 0.30), ("A4", 0.55), ("G4", 0.55), ("A4", 1.05), ("F4", 0.55),
         ("D4", 1.50)),
        (("D4", 0.45), ("F4", 0.45), ("G4", 0.45), ("A4", 1.20), ("G4", 0.40), ("F4", 0.40), ("G4", 0.80), ("E4", 0.50),
         ("D4", 1.60)),
        (("D5", 0.80), ("C5", 0.40), ("A4", 0.40), ("G4", 0.80), ("A4", 0.40), ("C5", 0.40), ("D5", 0.50), ("F5", 0.35),
         ("E5", 0.40), ("D5", 0.40), ("A4", 1.70)),
    )
    notes = tunes[i % len(tunes)]
    total = sum(length for _name, length in notes) + 0.9
    out = np.zeros(secs(total))
    at = 0.0
    for name, length in notes:
        put(out, flute_note(rng, NOTE[name], length * 1.04), at, 0.9)
        at += length
    return far(rng, out, 0.12, 0.6)


# ====================================================================== birds
def tweet(f0, f1, dur, harm=0.12, vib=0.0, rate=28.0, curve=1.0):
    """One note of a bird: a whistle that slides from f0 to f1."""
    n = secs(dur)
    u = np.arange(n) / max(n - 1, 1)
    f = f0 * (f1 / f0) ** (u ** curve)
    if vib:
        f = f * (1.0 + vib * np.sin(TAU * rate * times(n)))
    ph = TAU * np.cumsum(f) / SR
    return (np.sin(ph) + harm * np.sin(2.0 * ph) + 0.4 * harm * np.sin(3.0 * ph)) * np.sin(np.pi * u) ** 0.7


def bird_tit(rng, i):
    hi = rng.uniform(4000.0, 4600.0)
    lo = hi * rng.uniform(0.72, 0.80)
    out = np.zeros(secs(1.6))
    at = 0.02
    for _ in range(int(rng.integers(2, 5))):
        put(out, tweet(hi, hi * 0.97, 0.09), at)
        at += 0.12
        put(out, tweet(lo, lo * 0.96, 0.13), at)
        at += 0.13 + rng.uniform(0.09, 0.14)
    return far(rng, out[:secs(at + 0.02)], 0.2)


def bird_finch(rng, i):
    out = np.zeros(secs(1.6))
    at = 0.02
    high = rng.uniform(5200.0, 5900.0)
    count = int(rng.integers(9, 14))
    for k in range(count):
        f = high - 160.0 * k
        put(out, tweet(f, f * 0.78, 0.038), at, 0.7 + 0.3 * k / count)
        at += 0.066 - 0.0015 * k
    for f0, f1, d in ((3900.0, 5200.0, 0.06), (5200.0, 3000.0, 0.09), (3400.0, 4300.0, 0.05)):
        put(out, tweet(f0, f1, d), at)
        at += d + 0.012
    return far(rng, out[:secs(at + 0.02)], 0.2)


def bird_black(rng, i):
    out = np.zeros(secs(2.2))
    at = 0.02
    k = rng.uniform(0.9, 1.1)
    phrase = ((2100.0, 2350.0, 0.18), (2600.0, 2250.0, 0.22), (1900.0, 2050.0, 0.15), (2450.0, 2800.0, 0.20),
              (3100.0, 2700.0, 0.12))
    for j in range(4 + i % 2):
        f0, f1, d = phrase[(j + i * 2) % len(phrase)]
        put(out, tweet(f0 * k, f1 * k, d, harm=0.2, vib=0.012), at, rng.uniform(0.8, 1.0))
        at += d + rng.uniform(0.05, 0.09)
    return far(rng, out[:secs(at + 0.02)], 0.24)


def bird_warble(rng, i):
    out = np.zeros(secs(1.5))
    at = 0.02
    for _ in range(int(rng.integers(7, 11))):
        d = rng.uniform(0.045, 0.075)
        put(out, tweet(rng.uniform(3000.0, 6200.0), rng.uniform(3000.0, 6200.0), d, harm=0.08), at,
            rng.uniform(0.6, 1.0))
        at += d + rng.uniform(0.02, 0.04)
    return far(rng, out[:secs(at + 0.02)], 0.2)


def _hoot(f0, f1, dur, rise=0.2, fall=0.45, harm=(0.25, 0.08), trem=0.0):
    n = secs(dur)
    u = np.arange(n) / n
    ph = TAU * np.cumsum(f0 + (f1 - f0) * u) / SR
    env = _edge(u / rise) * _edge((1.0 - u) / fall) * (1.0 + trem * np.sin(TAU * 6.0 * times(n)))
    return (np.sin(ph) + harm[0] * np.sin(2.0 * ph) + harm[1] * np.sin(3.0 * ph)) * env


def cuckoo(rng, i):
    """The cuckoo's 'cu-coo': two soft, hollow notes, a third apart, each swelling in gently and sliding a
    little down at its end; nearly pure, with a breath of air on them (the user's wish: the old one, two flat
    tones with overtones that came on at once, sounded like a horn's honk)."""
    out = np.zeros(secs(2.8))
    at = 0.03
    f = rng.uniform(640.0, 690.0)
    for k in range(2):
        cu = _hoot(f, f * 0.95, 0.17, 0.45, 0.5, (0.05, 0.0))
        coo = _hoot(f * 0.80, f * 0.74, 0.30, 0.35, 0.6, (0.05, 0.0))
        for part in (cu, coo):
            part += hiss(rng, len(part), f * 0.7, f * 1.5) * 0.04 * np.abs(part)
        put(out, cu, at, 0.85)
        put(out, coo, at + 0.27, 0.9)
        at += 1.05 + rng.uniform(-0.05, 0.08)
    return far(rng, out[:secs(at)], 0.3, 0.7)


def woodpecker(rng, i):
    out = np.zeros(secs(1.1))
    at = 0.01
    count = int(rng.integers(11, 16))
    for k in range(count):
        knock = ring(rng, secs(0.05), (780.0, 1560.0, 2500.0), (0.012, 0.008, 0.005), (1.0, 0.6, 0.4))
        put(out, knock, at, 0.5 + 0.5 * math.sin(math.pi * (k + 0.5) / count))
        at += 0.056 - 0.0012 * k
    return far(rng, out[:secs(at + 0.05)], 0.35, 0.7)


def _owl_hoot(rng, f0, f1, dur, quaver=0.0, rise=0.3, fall=0.5):
    """One hoot of a tawny owl: a hollow, breathy tone, swelling in; quaver: the pitch and the strength
    shake, as at the end of its song."""
    n = secs(dur)
    u = np.arange(n) / n
    t = times(n)
    f = (f0 + (f1 - f0) * u) * (1.0 + quaver * 0.035 * np.sin(TAU * 9.0 * t) * u)
    ph = TAU * np.cumsum(f) / SR
    tone = np.sin(ph) + 0.12 * np.sin(2.0 * ph) + 0.03 * np.sin(3.0 * ph)
    env = _edge(u / rise) * _edge((1.0 - u) / fall) * (1.0 + quaver * 0.35 * np.sin(TAU * 9.0 * t) * u)
    air = hiss(rng, n, f0 * 0.6, f0 * 2.4) * 0.10
    return (tone + air) * env


def _kewick(rng):
    """The female tawny owl's 'ke-wick': sharp, hoarse, rising."""
    n = secs(0.34)
    u = np.arange(n) / n
    out = np.zeros(n)
    for at, d, f0, f1, g in ((0.0, 0.07, 1500.0, 1650.0, 0.6), (0.11, 0.2, 1350.0, 1850.0, 1.0)):
        m = secs(d)
        call = _harsh(f0, d, ((1700.0, 1.0, 0.5), (3200.0, 0.4, 0.4)), rasp=0.35, rasp_rate=120.0,
                      bend=(f1 - f0) / f0, attack=0.1, release=0.5)
        put(out, call, at, g)
    return out


def owl(rng, i):
    """A tawny owl in the night (the user's wish: something one hears and knows): the male's long
    'hoooo', a pause, a short 'hu' and the quavering 'hu-hu-hoooo'; or the female's sharp 'ke-wick'; or
    the two answering each other."""
    out = np.zeros(secs(4.6))
    f = rng.uniform(380.0, 420.0)
    at = 0.03
    if i % 3 in (0, 2):
        put(out, _owl_hoot(rng, f, f * 0.97, 0.55, 0.0, 0.25, 0.45), at)
        at += 0.55 + rng.uniform(0.9, 1.3)
        put(out, _owl_hoot(rng, f * 1.02, f, 0.12, 0.0, 0.3, 0.5), at, 0.7)
        at += 0.20
        for k in range(3):
            put(out, _owl_hoot(rng, f * 1.03, f * 1.0, 0.08, 0.0, 0.3, 0.5), at, 0.6)
            at += 0.13
        put(out, _owl_hoot(rng, f * 1.04, f * 0.95, 0.85, 1.0, 0.15, 0.4), at)
        at += 0.85
        if i % 3 == 2:
            at += 0.4
            put(out, _kewick(rng), at, 0.55)
            at += 0.34
    else:
        put(out, _kewick(rng), at)
        at += 0.34 + rng.uniform(0.8, 1.2)
        put(out, _kewick(rng), at, 0.85)
        at += 0.34
    return far(rng, out[:secs(at + 0.05)], 0.35, 0.9)


# ====================================================================== raven, pigeon, falcon
def _harsh(f, dur, formants, rasp=0.0, rasp_rate=70.0, bend=0.0, attack=0.04, release=0.4):
    """A rough, buzzy call: a tone rich in overtones, coloured by a few broad humps (the throat), with
    an optional rattle on it. f may glide by `bend` (a fraction) over the call."""
    n = secs(dur)
    u = np.arange(n) / n
    fr = f * (1.0 + bend * (np.sin(np.pi * u) - 0.5))
    ph = TAU * np.cumsum(fr) / SR
    tone = np.zeros(n)
    for h in range(1, int(min(40, 6000.0 / f)) + 1):
        fh = f * h
        g = sum(a * math.exp(-0.5 * (math.log2(fh / fc) / w) ** 2) for fc, a, w in formants) + 0.03
        tone += g / h ** 0.35 * np.sin(h * ph + 0.9 * h)
    if rasp:
        tone *= 1.0 - rasp + rasp * (0.5 + 0.5 * np.sin(TAU * rasp_rate * times(n))) ** 2
    env = np.minimum(1.0, u / attack) * np.clip((1.0 - u) / release, 0.0, 1.0) ** 0.8
    return tone * env


def croak(rng, i):
    """The raven: one to three deep, hollow 'krok's."""
    out = np.zeros(secs(1.8))
    at = 0.02
    f = rng.uniform(260.0, 320.0)
    for k in range(int(rng.integers(1, 4))):
        d = rng.uniform(0.22, 0.32)
        call = _harsh(f * (1.0 - 0.04 * k), d, ((900.0, 1.0, 0.45), (1600.0, 0.6, 0.35), (2600.0, 0.2, 0.3)),
                      rasp=0.55, rasp_rate=rng.uniform(55.0, 75.0), bend=0.12, attack=0.12)
        call += hiss(rng, len(call), 600.0, 3000.0, -3.0) * 0.08 * np.max(np.abs(call))
        put(out, call, at, 1.0 - 0.1 * k)
        at += d + rng.uniform(0.18, 0.35)
    return far(rng, out[:secs(at + 0.05)], 0.28, 0.7)


def _raven_call(rng, f, dur, kind="kraa"):
    """One call of a raven (the user's wish: the old one was a plain buzz). A raven's voice is hoarse: its
    pulses come unevenly, every other one weaker (that roughness is what makes it a croak), with breath
    rushing through, and it rings in a long throat. kind: "kraa" (open, the pitch rising and falling
    away), "kronk" (deep, short, pressed), "rrok" (deep and rolling: the voice rattles)."""
    n = secs(dur)
    u = np.arange(n) / n
    if kind == "kraa":
        contour = 1.0 + 0.10 * np.sin(np.pi * np.clip(u / 0.5, 0.0, 1.0)) - 0.16 * _edge((u - 0.5) / 0.5)
        open_part, rough, breath = 0.42, 0.45, 0.30
        throat = [(700.0, 170.0), (1320.0, 210.0), (2250.0, 260.0), (3350.0, 340.0)]
    else:
        contour = 1.05 - 0.12 * u
        open_part, rough, breath = 0.30, 0.60, 0.22
        throat = [(540.0, 140.0), (1080.0, 180.0), (2050.0, 240.0), (3000.0, 320.0)]
    fr = f * contour * _wander(rng, n, 30.0, 0.035)
    src = _folds(fr, open_part)
    cyc = np.floor(np.cumsum(fr) / SR) % 2.0                # every other pulse weaker: the hoarseness
    src = src * (1.0 - rough * cyc)
    src += hiss(rng, n, 500.0, 5000.0, -3.0) * rms(src) * breath
    voice = _tract(src, throat)
    env = np.minimum(1.0, u / 0.05) * np.clip((1.0 - u) / 0.3, 0.0, 1.0) ** 0.7
    if kind == "rrok":
        env = env * (0.5 + 0.5 * np.abs(np.sin(TAU * 14.0 * times(n))))     # the rattle
    return voice * env


def _raven_tok(rng):
    """The raven's knock: a hollow 'tok', like a stick on a hollow log."""
    n = secs(0.07)
    out = ring(rng, n, (1150.0, 1900.0, 2900.0), (0.011, 0.007, 0.004), (1.0, 0.55, 0.3))
    out += hiss(rng, n, 900.0, 4000.0) * strike(n, 0.004) * 0.35
    return out


def croak(rng, i):
    """The raven: a few hoarse 'kraa's falling away, a deep 'kronk' or two, a 'kraa' and a rolling 'rrok',
    or its knocking 'tok-tok-tok' and a 'kronk' after it (one take each)."""
    out = np.zeros(secs(2.4))
    at = 0.02
    f = rng.uniform(420.0, 500.0)
    if i % 4 == 0:
        for k in range(int(rng.integers(2, 5))):
            d = rng.uniform(0.30, 0.42)
            put(out, _raven_call(rng, f * (1.0 - 0.035 * k), d, "kraa"), at, 1.0 - 0.08 * k)
            at += d + rng.uniform(0.22, 0.36)
    elif i % 4 == 1:
        for k in range(int(rng.integers(1, 3))):
            d = rng.uniform(0.18, 0.25)
            put(out, _raven_call(rng, f * 0.72, d, "kronk"), at)
            at += d + rng.uniform(0.25, 0.4)
    elif i % 4 == 2:
        d = rng.uniform(0.32, 0.40)
        put(out, _raven_call(rng, f, d, "kraa"), at)
        at += d + 0.3
        d = rng.uniform(0.38, 0.5)
        put(out, _raven_call(rng, f * 0.68, d, "rrok"), at, 0.9)
        at += d
    else:
        for k in range(int(rng.integers(3, 5))):
            put(out, _raven_tok(rng), at, 0.8)
            at += rng.uniform(0.11, 0.15)
        at += 0.2
        d = rng.uniform(0.2, 0.26)
        put(out, _raven_call(rng, f * 0.74, d, "kronk"), at)
        at += d
    return far(rng, out[:secs(at + 0.05)], 0.3, 0.8)


def grunt(rng, i):
    """A wild pig rooting about: a few short, rough, nasal grunts through the snout (the user's wish)."""
    out = np.zeros(secs(1.4))
    at = 0.02
    f = rng.uniform(95.0, 130.0)
    for k in range(int(rng.integers(2, 5))):
        d = rng.uniform(0.11, 0.2)
        n = secs(d)
        u = np.arange(n) / n
        fr = f * (1.08 - 0.15 * u) * _wander(rng, n, 25.0, 0.05)
        src = _folds(fr, 0.35)
        src = src * (1.0 - 0.6 * (np.floor(np.cumsum(fr) / SR) % 2.0))         # rough
        src += hiss(rng, n, 300.0, 3500.0, -3.0) * rms(src) * 0.6                # breath through the snout
        v = _tract(src, [(420.0, 130.0), (1050.0, 200.0), (2300.0, 300.0)])
        env = np.minimum(1.0, u / 0.12) * np.clip((1.0 - u) / 0.45, 0.0, 1.0)
        env = env * (0.65 + 0.35 * np.abs(np.sin(TAU * 22.0 * times(n))))      # the rattle in it
        put(out, v * env, at, 1.0 - 0.1 * k)
        at += d + rng.uniform(0.08, 0.22)
    return out[:secs(at + 0.03)]


def pig_snore(rng, i):
    """A wild pig asleep (the user's wish): a slow, rattling snore through the snout as it breathes in,
    and a soft puff of air as it breathes out."""
    n_in = secs(rng.uniform(0.8, 1.05))
    u = np.arange(n_in) / n_in
    f = rng.uniform(62.0, 78.0) * (1.0 + 0.08 * np.sin(np.pi * u)) * _wander(rng, n_in, 8.0, 0.04)
    src = _folds(f, 0.3)
    src = src * (1.0 - 0.5 * (np.floor(np.cumsum(f) / SR) % 2.0))
    src += hiss(rng, n_in, 200.0, 3000.0, -4.0) * rms(src) * 0.9
    snore = _tract(src, [(380.0, 120.0), (900.0, 180.0), (2100.0, 260.0)])
    snore *= swell(n_in, 0.55, 1.2) * (0.55 + 0.45 * np.abs(np.sin(TAU * 31.0 * times(n_in))))
    n_out = secs(0.7)
    puff = _tract(hiss(rng, n_out, 150.0, 2200.0, -4.0), [(420.0, 200.0), (1100.0, 300.0)]) * swell(n_out, 0.25, 1.5)
    out = np.zeros(n_in + secs(0.12) + n_out)
    put(out, snore, 0.0)
    put(out, puff * rms(snore) / rms(puff) * 0.45, n_in / SR + 0.12)
    return out


def snort(rng, i):
    """A wild pig that bolts: one hard blow of air through the snout, fluttering."""
    n = secs(0.32)
    u = np.arange(n) / n
    x = hiss(rng, n, 250.0, 3200.0, -2.0)
    x = _tract(x, [(500.0, 180.0), (1300.0, 260.0)])
    env = (1.0 - np.exp(-times(n) / 0.006)) * np.exp(-times(n) / 0.11)
    return x * env * (0.7 + 0.3 * np.sin(TAU * 38.0 * times(n)))


def hoof(rng, i):
    """A running deer, goat or pig: two hooves striking the forest floor close together, a sharp knock
    of horn on earth, and the leaves flying (not a man's boot: the old sound was that, pitched down, and
    from far off it was a dull thump nobody could place)."""
    n = secs(0.22)
    out = np.zeros(n)
    for at, g in ((0.0, 1.0), (rng.uniform(0.035, 0.06), 0.75)):
        m = secs(0.08)
        knock = ring(rng, m, (rng.uniform(420.0, 520.0), rng.uniform(900.0, 1100.0)), (0.008, 0.005), (1.0, 0.5))
        knock += _press(rng, m, 120.0, 1600.0, 0.0015, 0.014) * 0.8
        put(out, knock, at, g)
    out += _crunch(rng, n, int(rng.integers(8, 13)), 0.0, 0.1, 900.0, 7000.0) * 0.4
    return out


def paw(rng, i):
    """The bear walking: a heavy, soft pad on the ground and the litter under it."""
    n = secs(0.3)
    out = _press(rng, n, 60.0, 600.0, 0.008, 0.05) * 0.8
    out += _crunch(rng, n, int(rng.integers(6, 10)), 0.01, 0.12, 700.0, 5000.0) * 0.3
    return out


def coo(rng, i):
    """A pigeon: a soft, throaty 'hoo-roo-coo', swelling in the middle."""
    out = np.zeros(secs(1.6))
    f = rng.uniform(320.0, 360.0)
    at = 0.02
    for d, rise, fall, g in ((0.16, 1.00, 1.04, 0.6), (0.42, 1.06, 0.92, 1.0), (0.22, 0.95, 0.90, 0.7)):
        n = secs(d)
        u = np.arange(n) / n
        ph = TAU * np.cumsum(f * (rise + (fall - rise) * u)) / SR
        tone = np.sin(ph) + 0.35 * np.sin(2.0 * ph) + 0.1 * np.sin(3.0 * ph)
        tone *= 0.8 + 0.2 * np.sin(TAU * 32.0 * times(n))           # the purr in the throat
        put(out, tone * np.sin(np.pi * u) ** 0.8, at, g)
        at += d + 0.04
    return far(rng, out[:secs(at + 0.05)], 0.14, 0.4)


def kak(rng, i):
    """The peregrine: a harsh, rapid 'kek-kek-kek-kek'."""
    out = np.zeros(secs(1.6))
    at = 0.02
    f = rng.uniform(1500.0, 1750.0)
    count = int(rng.integers(5, 10))
    for k in range(count):
        d = 0.075
        call = _harsh(f * (1.0 + 0.02 * math.sin(k)), d, ((2200.0, 1.0, 0.4), (3600.0, 0.5, 0.3)),
                      rasp=0.4, rasp_rate=180.0, bend=0.15, attack=0.15, release=0.5)
        put(out, call, at, 0.85 + 0.15 * math.sin(k * 0.7))
        at += d + rng.uniform(0.045, 0.06)
    return far(rng, out[:secs(at + 0.03)], 0.3, 0.8)


def spell(rng, i):
    """Selene's spell: a shimmer of high, bell-like tones rising out of a soft rush of air."""
    n = secs(2.0)
    t = times(n)
    out = hiss(rng, n, 1500.0, 9000.0, -2.0) * 0.10 * swell(n, 0.35, 1.2)
    base = rng.uniform(620.0, 700.0)
    for k, ratio in enumerate((1.0, 1.5, 2.0, 2.52, 3.0, 4.0)):
        at = 0.08 + 0.13 * k
        m = n - secs(at)
        u = times(m)
        f = base * ratio * (1.0 + 0.04 * u)
        ph = TAU * np.cumsum(f) / SR
        tone = (np.sin(ph) + 0.3 * np.sin(2.76 * ph)) * (1.0 - np.exp(-u / 0.01)) * np.exp(-u / 0.55)
        tone *= 1.0 + 0.3 * np.sin(TAU * 6.0 * u + k)
        put(out, tone, at, 0.42 / (1.0 + 0.25 * k))
    return far(rng, out, 0.35, 1.0)


def owl_deep(rng, i):
    """A great owl, far off in the dark: two deep, breathy notes, the second lower. "Oo-hu"."""
    out = np.zeros(secs(1.5))
    f = rng.uniform(262.0, 290.0)
    put(out, _hoot(f * 1.02, f * 1.06, 0.34, 0.25, 0.45, (0.10, 0.03)), 0.03)
    put(out, _hoot(f * 0.93, f * 0.78, 0.50, 0.15, 0.6, (0.10, 0.03)), 0.03 + rng.uniform(0.40, 0.46), 0.75)
    out += hiss(rng, len(out), 200.0, 900.0, -3.0) * np.abs(out) * 0.12        # the breath in it
    return far(rng, out, 0.4, 0.9)


def _call(rng, shape, harm, rough=0.0, breath=0.0, smooth=0.012):
    """One note of a bird's voice, drawn through the points of shape: (time, pitch in Hz, loudness
    0 .. 1). harm gives the strength of the overtones (the first is the note itself); rough makes
    the voice hoarse, breath puts air into it."""
    pts = np.array(shape, dtype=np.float64)
    n = secs(pts[-1, 0])
    t = times(n)
    k = max(secs(smooth), 3)
    win = np.hanning(k) / np.hanning(k).sum()
    f = np.convolve(np.pad(np.interp(t, pts[:, 0], pts[:, 1]), k, mode="edge"), win, "same")[k:-k]
    loud = np.convolve(np.pad(np.interp(t, pts[:, 0], pts[:, 2]), k, mode="edge"), win, "same")[k:-k]
    if rough:
        f = f * _wander(rng, n, 90.0, rough)
    ph = TAU * np.cumsum(f) / SR
    out = np.zeros(n)
    for h, a in enumerate(harm, 1):
        out += a * np.sin(h * ph + 1.3 * h)
    out = out / max(sum(harm), 1e-9)
    if breath:
        out = out + hiss(rng, n, float(pts[:, 1].min()) * 1.5, 6000.0, -3.0) * breath
    return out * loud


def owl_kewick(rng, i):
    """The hen owl's call, as recorded: a hoarse, sharp note that jumps up and holds, again and
    again, twice a second. "Ke-wick, ke-wick". Its weight lies in the overtones, at 2 to 3 kHz."""
    out = np.zeros(secs(4.0))
    at = 0.03
    f = rng.uniform(1020.0, 1090.0)                         # the pitch it holds
    count = int(rng.integers(4, 7))
    for k in range(count):
        d = rng.uniform(0.30, 0.35)
        g = f * rng.uniform(0.985, 1.015)
        note = _call(rng, ((0.0, g * 0.68, 0.0), (0.03, g * 0.85, 0.55), (0.10, g * 0.88, 0.9), (0.14, g, 1.0),
                           (d - 0.08, g * 0.99, 0.8), (d - 0.03, g * 0.97, 0.3), (d, g * 0.95, 0.0)),
                     (1.0, 1.5, 1.15, 0.5, 0.22, 0.1), 0.012, 0.03)
        put(out, note, at, min(1.0, 0.6 + 0.2 * k) * rng.uniform(0.85, 1.0))
        at += rng.uniform(0.48, 0.56)
    return far(rng, out[:secs(at - 0.15)], 0.25, 0.6)


def owl_tawny(rng, i):
    """The tawny owl's song, as recorded: one long clear note that rises and then sinks away, a
    wait, a short soft "hu", and a long note that trembles. It sings far higher than one thinks:
    at 800 to 900 Hz, and almost without overtones."""
    f = rng.uniform(850.0, 900.0) / 900.0
    pure = (1.0, 0.03, 0.02)
    out = np.zeros(secs(5.2))
    put(out, _call(rng, ((0.0, 820 * f, 0.0), (0.06, 825 * f, 0.30), (0.12, 810 * f, 0.35), (0.20, 898 * f, 0.9),
                         (0.25, 904 * f, 1.0), (0.50, 878 * f, 0.9), (0.57, 822 * f, 0.6), (0.72, 750 * f, 0.38),
                         (0.86, 690 * f, 0.0)), pure, breath=0.01, smooth=0.03), 0.03)
    at = 0.03 + 0.86 + rng.uniform(1.4, 1.8)
    put(out, _call(rng, ((0.0, 808 * f, 0.0), (0.05, 812 * f, 0.35), (0.11, 810 * f, 0.25), (0.14, 922 * f, 0.13),
                         (0.28, 905 * f, 0.0)), pure, breath=0.01, smooth=0.02), at)
    at += 0.28 + rng.uniform(0.32, 0.42)
    d = rng.uniform(1.0, 1.2)
    rate = rng.uniform(8.5, 10.0)                           # the tremble
    pts = []
    for t in np.arange(0.0, d + 1e-9, 0.008):
        u = t / d
        shake = math.sin(TAU * rate * t) * min(1.0, u / 0.2)
        loud = _edge(u / 0.12) * _edge((1.0 - u) / 0.45) * (0.8 + 0.2 * shake * (0.4 + 0.6 * u))
        pts.append((t, (865.0 - 100.0 * u ** 1.5) * f * (1.0 + 0.022 * shake), float(loud) if 0.0 < t < d - 0.004 else 0.0))
    put(out, _call(rng, pts, pure, breath=0.01, smooth=0.01), at)
    return far(rng, out[:secs(at + d + 0.02)], 0.3, 0.8)


def owl_little(rng, i):
    """A little owl: a soft, clear whistle that rises and ends like a question, a few times over."""
    out = np.zeros(secs(4.2))
    at = 0.03
    f = rng.uniform(640.0, 720.0)
    for k in range(int(rng.integers(2, 4))):
        d = rng.uniform(0.42, 0.50)
        n = secs(d)
        u = np.arange(n) / n
        ph = TAU * np.cumsum(f * (1.0 + 0.10 * u + 0.55 * u ** 4)) / SR
        note = (np.sin(ph) + 0.12 * np.sin(2.0 * ph)) * _edge(u / 0.25) * _edge((1.0 - u) / 0.10)
        put(out, note, at, 1.0 - 0.08 * k)
        at += d + rng.uniform(0.75, 1.0)
    return far(rng, out[:secs(at - 0.6)], 0.32, 0.8)


# ====================================================================== sleeper, eagle, wolves, lion, bear
def snore(rng, i):
    """A man asleep: a low rattling breath in through the nose, and a soft sigh out."""
    n = secs(2.7)
    t = times(n)
    inhale = rng.uniform(0.95, 1.25)
    k_in = np.clip(t / inhale, 0.0, 1.0)
    env_in = np.sin(np.pi * k_in) ** 1.4 * (t < inhale)
    rate = rng.uniform(24.0, 32.0) + 4.0 * k_in                     # the soft palate flutters
    beat = (0.5 + 0.5 * np.sin(TAU * np.cumsum(np.full(n, rate)) / SR)) ** 2.0
    rattle = spectral(rng.standard_normal(n), lambda f: band_gain(f, 60.0, 900.0, 0.6, -6.0))
    rattle = rattle / rms(rattle)
    f0 = rng.uniform(80.0, 105.0)
    chest = np.sin(TAU * np.cumsum(np.full(n, f0)) / SR)
    breath_in = (rattle * (0.25 + 0.75 * beat) + chest * 0.35 * beat) * env_in
    k_out = np.clip((t - inhale - 0.25) / 1.1, 0.0, 1.0)
    env_out = np.sin(np.pi * k_out) * ((t > inhale + 0.25) & (k_out < 1.0)) * 0.30
    sigh = spectral(rng.standard_normal(n), lambda f: band_gain(f, 250.0, 2200.0, 0.6, -6.0))
    sigh = sigh / rms(sigh)
    return breath_in + sigh * env_out


def eagle(rng, i):
    """The eagle: a run of thin, piping cries that fall away."""
    out = np.zeros(secs(1.6))
    at = 0.02
    f = rng.uniform(3000.0, 3400.0)
    count = int(rng.integers(4, 7))
    for k in range(count):
        d = 0.15 - 0.012 * k
        put(out, tweet(f * (1.0 - 0.035 * k), f * (0.74 - 0.02 * k), d, harm=0.28, curve=0.7), at, 1.0 - 0.09 * k)
        at += d + 0.055
    return far(rng, out[:secs(at + 0.03)], 0.3, 0.8)


def _wander(rng, n, rate, depth):
    """A random drift around 1, about `rate` turns a second (no living throat holds still)."""
    k = max(int(n / SR * rate * 2.0) + 4, 4)
    x = np.interp(np.linspace(0.0, k - 1.0, n), np.arange(k), rng.standard_normal(k))
    return 1.0 + depth * x


def _tract(x, formants, ring=0.06):
    """Send a sound through a throat and mouth: a row of resonances, each (frequency, width in Hz),
    one behind the other as in a tube. This is what turns a buzz into a voice."""
    n = len(x) + secs(ring)
    z = np.exp(-1j * TAU * np.fft.rfftfreq(n, 1.0 / SR) / SR)
    h = np.ones(len(z), dtype=complex)
    for fc, bw in formants:
        r = math.exp(-math.pi * bw / SR)
        c = 2.0 * r * math.cos(TAU * fc / SR)
        h *= (1.0 - c + r * r) / (1.0 - c * z + r * r * z * z)
    return np.fft.irfft(np.fft.rfft(x, n) * h, n)[:len(x)]


def _mouth(x, shut, wide, how):
    """The same, while the mouth moves: `how` (0 .. 1, one value per sample) says how far it is open."""
    return _tract(x, shut) * (1.0 - how) + _tract(x, wide) * how


def _tube(length, first=1.0, count=9, width=90.0):
    """The resonances of a throat `length` metres long that is shut at one end; `first` shifts the
    lowest one, which is what opening the jaw does."""
    step = 343.0 / (2.0 * length)
    return [((k + 0.5) * step * (first if k == 0 else 1.0), width * (1.0 + 0.45 * k)) for k in range(count)]


def _folds(f, open_part):
    """What the vocal folds let through at the pitch f (one value per sample): a puff of air for
    each time they open, then nothing while they are shut. The longer they stay open (open_part,
    0 .. 1), the softer and rounder the voice."""
    p = np.cumsum(f) / SR % 1.0
    up = 0.62 * open_part
    down = open_part - up
    g = np.where(p < up, 0.5 - 0.5 * np.cos(np.pi * p / np.maximum(up, 1e-6)),
                 np.where(p < open_part, np.cos(0.5 * np.pi * (p - up) / np.maximum(down, 1e-6)), 0.0))
    return np.diff(g, prepend=g[0]) * SR / np.maximum(f, 1.0) * 0.1


def _howl_voice(rng, shape, peak, length=0.22, strength=1.0):
    """One wolf's howl. shape is a list of (time, pitch as a part of the peak, loudness 0 .. 1):
    the voice is drawn through these points."""
    pts = np.array(shape, dtype=np.float64)
    n = secs(pts[-1, 0])
    t = times(n)
    pitch = np.interp(t, pts[:, 0], pts[:, 1])
    loud = np.interp(t, pts[:, 0], pts[:, 2])
    k = secs(0.05)                                          # round the corners of both lines
    win = np.hanning(k) / np.hanning(k).sum()
    pitch = np.convolve(np.pad(pitch, k, mode="edge"), win, "same")[k:-k]
    loud = np.convolve(np.pad(loud, k, mode="edge"), win, "same")[k:-k]
    f = peak * pitch * _wander(rng, n, 1.3, 0.007) * _wander(rng, n, 7.0, 0.003) * _wander(rng, n, 40.0, 0.0025)
    loud = loud * _wander(rng, n, 2.5, 0.07) * _wander(rng, n, 11.0, 0.03)
    # a loud note is pressed: the folds shut longer and the voice grows brighter
    src = _folds(f, np.clip(0.93 - 0.30 * loud * strength, 0.5, 0.95))
    breath = rng.standard_normal(n) * (0.012 + 0.03 * np.clip(1.0 - loud * 1.6, 0.0, 1.0))
    src = (src + breath) * loud ** 1.3
    # the muzzle points up and opens with the note: "oo" as it starts and ends, "oh" at its height
    shut = _tube(length, 0.80, width=70.0)
    wide = _tube(length * 0.93, 1.45, width=85.0)
    out = _mouth(src, shut, wide, np.clip(loud * 1.15 - 0.1, 0.0, 1.0) ** 1.5)
    return out / rms(out)


def _valley(rng, x, wet=0.5, tail=1.3, slap=(0.31, 0.58)):
    """A call heard across the valley at night: the far slopes give it back, late and dull, and the
    air takes its edge off."""
    x = spectral(x, lambda f: 1.0 / (1.0 + (f / 2600.0) ** 2))
    n = secs(tail)
    t = times(n)
    ir = hiss(rng, n, 180.0, 2600.0, -5.0) * np.exp(-t / (tail * 0.30)) * _edge(t / 0.05)
    for d in slap:                                          # two slopes answer on their own
        m = secs(0.05)
        a = secs(d * rng.uniform(0.9, 1.1))
        ir[a:a + m] += hiss(rng, m, 200.0, 1800.0, -4.0) * swell(m, 0.3) * 2.2 * math.exp(-d / 0.5)
    ir /= math.sqrt(float(np.sum(ir * ir)))
    out = convolve(x, ir) * wet
    out[:len(x)] += x
    return out


def howl(rng, i):
    """Wolves at night, far off. Take 0 is one long, falling howl; in take 1 the voice breaks from a
    low note up into the high one; in take 2 a second wolf joins the first, at its own pitch."""
    peak = rng.uniform(445.0, 485.0)
    if i == 0:
        d = rng.uniform(4.5, 4.9)
        out = _howl_voice(rng, ((0.0, 0.60, 0.0), (0.12, 0.64, 0.30), (0.50, 0.97, 0.80), (0.85, 1.00, 1.0),
                                (d * 0.55, 0.93, 0.95), (d - 1.0, 0.87, 0.75), (d - 0.35, 0.72, 0.30),
                                (d, 0.62, 0.0)), peak)
    elif i == 1:
        d = rng.uniform(4.3, 4.7)
        out = _howl_voice(rng, ((0.0, 0.60, 0.0), (0.10, 0.655, 0.45), (0.62, 0.668, 0.60), (0.66, 0.99, 0.70),
                                (1.0, 1.02, 1.0), (d * 0.6, 0.95, 0.9), (d - 0.9, 0.90, 0.7),
                                (d - 0.3, 0.76, 0.28), (d, 0.66, 0.0)), peak)
    else:
        d = rng.uniform(4.0, 4.3)
        out = np.zeros(secs(d + 0.9))
        put(out, _howl_voice(rng, ((0.0, 0.62, 0.0), (0.12, 0.66, 0.30), (0.55, 0.98, 0.85), (0.9, 1.00, 1.0),
                                   (d * 0.6, 0.92, 0.9), (d - 0.9, 0.86, 0.7), (d - 0.3, 0.72, 0.28),
                                   (d, 0.64, 0.0)), peak * 0.94))
        e = d - 0.5                                         # the other one: higher, and it wavers more
        put(out, _howl_voice(rng, ((0.0, 0.70, 0.0), (0.10, 0.74, 0.35), (0.40, 1.00, 0.9), (1.1, 1.03, 1.0),
                                   (1.25, 0.90, 0.85), (e * 0.7, 0.88, 0.85), (e - 0.7, 0.84, 0.6),
                                   (e - 0.25, 0.70, 0.25), (e, 0.62, 0.0)), peak * 1.23, 0.20, 0.8), 1.25, 0.6)
    return _valley(rng, out)


# The growl and the snarl of a wolf are not made up: they are rebuilt from measurements of
# recorded ones (game/wolfvoice.npz, written by tools/measure_growl.py; see the credits in the
# README). Two things were measured. The throat: which frequencies it lets ring, finely, and held
# fixed. And how it was struck: the strength of the sound that remains when the throat's ringing
# is taken out, in eight broad bands, 800 times a second. Here noise is given that strength and
# sent through that throat again. No recording is played: only the measurements are kept.
WOLF_VOICE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wolfvoice.npz")
STRIKE_EDGES = (60.0, 150.0, 300.0, 600.0, 1000.0, 1600.0, 2500.0, 4000.0, 8000.0)
STRIKE_RATE = 800                   # values a second
STRIKE_DB = 66.0                    # a table holds 0 .. 255 for -66 .. 0 dB
_wolf_voice = {}


def wolf_voice():
    """The measurements: {"growl_throat": (frequencies, dB), "growl": [tables], "snarl...": ...}."""
    if not _wolf_voice:
        with np.load(WOLF_VOICE) as z:
            for kind in ("growl", "snarl"):
                _wolf_voice[kind + "_throat"] = (z[kind + "_f"].astype(np.float64), z[kind + "_db"].astype(np.float64))
                _wolf_voice[kind] = [z[k] for k in sorted(z.files) if k.startswith(kind + "_take")]
    return _wolf_voice


def _analytic(x):
    """x with its other half: the length of it is the strength of x at each moment."""
    n = len(x)
    h = np.zeros(n)
    h[0] = 1.0
    h[1:(n + 1) // 2] = 2.0
    if n % 2 == 0:
        h[n // 2] = 1.0
    return np.fft.ifft(np.fft.fft(x) * h)


def strike_bands(x, rate=STRIKE_RATE, edges=STRIKE_EDGES):
    """The strength of x in each band, `rate` times a second: one row for each band."""
    hop = SR // rate
    rows = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        e = np.abs(_analytic(spectral(x, lambda f: band_gain(f, lo, hi, 0.15))))
        cut = min(hi - lo, rate * 0.45)
        rows.append(np.maximum(spectral(e, lambda f: 1.0 / (1.0 + (f / cut) ** 6)), 0.0)[::hop])
    return np.array(rows)


def _struck(rng, table, stretch=1.0, rate=STRIKE_RATE, edges=STRIKE_EDGES):
    """Noise with the measured strength in each band: what struck the throat."""
    gain = 10.0 ** ((table.astype(np.float64) - 255.0) * STRIKE_DB / 255.0 / 20.0) * (table > 0)
    n = int(table.shape[1] * SR / rate * stretch)
    at = np.arange(n) / SR * rate / stretch
    out = np.zeros(n)
    for k, (lo, hi) in enumerate(zip(edges[:-1], edges[1:])):
        c = _analytic(spectral(rng.standard_normal(n), lambda f: band_gain(f, lo, hi, 0.15)))
        c = np.real(c / np.maximum(np.abs(c), 1e-9))                # noise of even strength
        out += c * np.interp(at, np.arange(table.shape[1]), gain[k])
    return out


def through_throat(x, throat, scale=1.0, inverse=False):
    """Send x through the measured throat (frequencies, dB), which rings on after each blow and
    never before it. scale shifts its ringing (a smaller beast rings higher); inverse takes the
    ringing out of a recorded sound again."""
    n = len(x) + 8192
    f = np.fft.rfftfreq(n, 1.0 / SR)
    mag = 10.0 ** (np.maximum(np.interp(f / scale, throat[0], throat[1]), -60.0) / 20.0)
    cep = np.fft.irfft(np.log(mag), n)                              # (the "minimum phase" filter)
    w = np.zeros(n)
    w[0] = w[n // 2] = 1.0
    w[1:n // 2] = 2.0
    h = np.exp(np.fft.rfft(cep * w, n))
    spec = np.fft.rfft(x, n) * (1.0 / h if inverse else h) * band_gain(f, 55.0, 9000.0, 0.3)
    return np.fft.irfft(spec, n)[:len(x)]


def wolf_growl(rng, i):
    """A wolf that warns: a long, low, rough growl, as measured on a growling wolf."""
    v = wolf_voice()
    out = through_throat(_struck(rng, v["growl"][i % len(v["growl"])]), v["growl_throat"])
    t = times(len(out))
    return out * _edge(t / 0.05) * _edge((t[-1] - t) / 0.18)


def wolf_snarl(rng, i):
    """A wolf that springs: a short, harsh snarl, as measured. The second take is a smaller wolf:
    a little quicker, and its throat rings a little higher."""
    v = wolf_voice()
    k = i % len(v["snarl"])
    small = i // len(v["snarl"]) % 2 == 1
    out = through_throat(_struck(rng, v["snarl"][k], 0.92 if small else 1.0), v["snarl_throat"], 1.07 if small else 1.0)
    t = times(len(out))
    return out * _edge(t / 0.006) * _edge((t[-1] - t) / 0.10)


# ---------------------------------------------------------------------- Sammy, the camp's dog
def bark(rng, i):
    """A dog's bark: one or two short, open-mouthed shouts, the pitch jumping up and falling away. A
    medium dog: a shorter throat than a wolf's, a brighter voice."""
    out = np.zeros(secs(0.75))
    at = 0.0
    for k in range(1 if i % 3 == 2 else 2):
        d = rng.uniform(0.11, 0.16)
        n = secs(d)
        t = times(n)
        u = t / d
        peak = rng.uniform(430.0, 520.0) * (0.94 if k else 1.0)
        f = peak * (0.78 + 0.32 * np.clip(u / 0.25, 0.0, 1.0) - 0.30 * np.clip((u - 0.3) / 0.7, 0.0, 1.0))
        f = f * _wander(rng, n, 40.0, 0.02)
        loud = np.clip(u / 0.05, 0.0, 1.0) * np.clip((1.0 - u) / 0.55, 0.0, 1.0) ** 1.4
        src = _folds(f, np.full(n, 0.55)) + rng.standard_normal(n) * 0.08 * loud      # a hoarse, pressed voice
        src = src * loud
        shut = _tube(0.15, 0.85, width=110.0)
        wide = _tube(0.14, 1.55, width=130.0)
        v = _mouth(src, shut, wide, np.clip(loud * 1.3, 0.0, 1.0))
        v = v / rms(v)
        put(out, v, at, 1.0 if k == 0 else 0.8)
        at += d + rng.uniform(0.12, 0.20)
    return far(rng, out[:secs(at + 0.05)], wet=0.10, tail=0.25)


def pant(rng, i):
    """A dog panting after a run, or in the warmth: quick breaths through the open mouth, out and in,
    with a little voice in some of them."""
    n = secs(2.4)
    t = times(n)
    rate = rng.uniform(4.6, 5.6)                    # breaths out (and in) a second
    p = (t * rate) % 1.0
    out_b = np.sin(np.pi * np.clip(p / 0.45, 0.0, 1.0)) ** 1.6 * (p < 0.45)
    in_b = np.sin(np.pi * np.clip((p - 0.5) / 0.4, 0.0, 1.0)) ** 1.6 * ((p >= 0.5) & (p < 0.9)) * 0.55
    air = spectral(rng.standard_normal(n), lambda f: band_gain(f, 500.0, 5500.0, 0.5, -3.0)
                   * (0.6 + 1.2 * np.exp(-0.5 * (np.log2(np.maximum(f, 1.0) / 1500.0) / 0.5) ** 2)))
    air = air / rms(air)
    air_in = spectral(rng.standard_normal(n), lambda f: band_gain(f, 900.0, 6500.0, 0.5, -2.0))
    air_in = air_in / rms(air_in)
    wobble = _wander(rng, n, 2.0, 0.15)
    return (air * out_b + air_in * in_b) * wobble * _edge(t / 0.05) * _edge((t[-1] - t) / 0.1)


def sniff(rng, i):
    """A dog with his nose to the ground: a quick run of short sniffs in through the nose (three to six),
    and a little snort out at the end."""
    out = np.zeros(secs(1.4))
    at = 0.02
    for k in range(int(rng.integers(3, 7))):
        d = rng.uniform(0.06, 0.10)
        n = secs(d)
        t = times(n)
        x = spectral(rng.standard_normal(n), lambda f: band_gain(f, 1800.0, 7500.0, 0.5, -2.0))
        x = x / rms(x) * np.sin(np.pi * t / d) ** 1.2
        put(out, x, at, rng.uniform(0.7, 1.0))
        at += d + rng.uniform(0.03, 0.07)
    d = rng.uniform(0.12, 0.18)                 # out through the nose
    n = secs(d)
    t = times(n)
    x = spectral(rng.standard_normal(n), lambda f: band_gain(f, 600.0, 4000.0, 0.6, -3.0))
    x = x / rms(x) * np.exp(-t / (d * 0.35)) * _edge(t / 0.01)
    put(out, x, at + 0.06, 0.55)
    return out[:secs(at + 0.06 + d + 0.02)]


def croak(rng, i):
    """A frog: two or three throaty \"rib-bit\"s, each a fast rattle of pulses (some 28 a second) on a low,
    nasal note with its overtones, the second part of it a little higher."""
    out = np.zeros(secs(1.6))
    f0 = rng.uniform(260.0, 420.0)
    rate = rng.uniform(22.0, 32.0)
    at = 0.02
    for k in range(int(rng.integers(1, 4))):
        for part, (d, up) in enumerate(((rng.uniform(0.10, 0.16), 1.0), (rng.uniform(0.07, 0.11), 1.18))):
            n = secs(d)
            t = times(n)
            f = f0 * up * (1.0 + 0.06 * t / d)
            ph = np.cumsum(2.0 * np.pi * f / 44100.0)
            tone = np.sin(ph) + 0.7 * np.sin(2 * ph) + 0.45 * np.sin(3 * ph + 0.4) + 0.25 * np.sin(5 * ph)
            pulse = np.clip(np.sin(2.0 * np.pi * rate * t), 0.0, 1.0) ** 2
            x = tone * pulse * np.sin(np.pi * t / d) ** 0.6
            x = spectral(x, lambda q: band_gain(q, 200.0, 2600.0, 0.6, -2.0))
            put(out, x / (rms(x) + 1e-9), at, 0.9 if part == 0 else 0.75)
            at += d + 0.035
        at += rng.uniform(0.18, 0.30)
    return out[:secs(min(at, 1.6))]


def heron(rng, i):
    """The grey heron, startled into the air: one loud, harsh "fraank". The voice is pressed and hoarse,
    its pulses uneven, much breath rushing through it; it starts with a short rattle (the "fr"), opens
    on a broad "aa" and falls away at the end. Now and then a second, shorter one after it."""
    out = np.zeros(secs(1.6))
    at = 0.02
    calls = 2 if i % 3 == 2 else 1
    for k in range(calls):
        d = rng.uniform(0.38, 0.50) * (1.0 if k == 0 else 0.7)
        n = secs(d)
        u = np.arange(n) / n
        f = rng.uniform(300.0, 350.0) * (1.0 - 0.06 * k)
        contour = 0.86 + 0.20 * _edge(u / 0.18) - 0.30 * _edge((u - 0.55) / 0.45)
        fr = f * contour * _wander(rng, n, 35.0, 0.06)
        src = _folds(fr, 0.30)
        cyc = np.floor(np.cumsum(fr) / SR) % 3.0                # every third pulse weak: the hoarseness
        src = src * (1.0 - 0.55 * (cyc == 2.0))
        src += hiss(rng, n, 450.0, 6000.0, -2.0) * rms(src) * 0.55
        throat = [(820.0, 190.0), (1350.0, 230.0), (2450.0, 300.0), (3500.0, 420.0)]
        voice = _tract(src, throat)
        env = np.minimum(1.0, u / 0.04) * np.clip((1.0 - u) / 0.35, 0.0, 1.0) ** 0.8
        rattle = 1.0 - 0.6 * (1.0 - _edge(u / 0.16)) * (0.5 + 0.5 * np.sin(TAU * 32.0 * times(n)))
        voice = voice * env * rattle
        put(out, voice / rms(voice), at, 1.0 if k == 0 else 0.75)
        end = at + d
        at = end + rng.uniform(0.25, 0.4)
    return far(rng, out[:secs(end + 0.05)], 0.25, 0.8)


def buzz(rng, i):
    """Mosquitoes about the ears: a thin whine near 600 Hz that wavers and swells as they come and go."""
    d = rng.uniform(1.6, 2.4)
    n = secs(d)
    t = times(n)
    f = rng.uniform(540.0, 680.0) * (1.0 + 0.025 * np.sin(2 * np.pi * rng.uniform(3.0, 6.0) * t)
                                      + 0.04 * np.sin(2 * np.pi * 0.7 * t + rng.uniform(0, 6)))
    ph = np.cumsum(2.0 * np.pi * f / 44100.0)
    x = sum(np.sin(k * ph) / k ** 1.1 for k in range(1, 7))
    x += 0.6 * sum(np.sin(k * ph * 1.013 + 1.0) / k ** 1.1 for k in range(1, 7))   # a second one, a hair apart
    env = swell(n, rng.uniform(0.35, 0.65), 1.4) * (0.7 + 0.3 * np.sin(2 * np.pi * rng.uniform(0.8, 1.6) * t) ** 2)
    x = x * env
    return x / (rms(x) + 1e-9)


# ---------------------------------------------------------------------- the mountain lion and the bear
# Their cries are voices, not rattles: a clear note with its overtones under the roughness, which the
# wolf's eight broad bands would blur into a whisper. So they are measured more finely: a map of how
# strong the sound is at each pitch, many times a second (tools/measure_lion.py and
# tools/measure_bear.py take it from a recording and write game/lionvoice.npz and game/bearvoice.npz).
# The game plays no recording: it builds a sound that has this strength at every pitch and moment.
#   the lion   a column every 43 Hz up to 6 kHz, a row 172 times a second
#   the bear   a column every 21.5 Hz up to 3 kHz (its voice is an octave lower, its overtones lie
#              closer), a row 86 times a second
LION_VOICE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lionvoice.npz")
BEAR_VOICE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bearvoice.npz")
MAP_DB = 60.0                       # a map holds 0 .. 255 for -60 .. 0 dB
_voice_maps = {}


def voice_map(path):
    """The measurements in a file: {"map": the map of strength (rows: moments, columns: pitches),
    "window": the samples one row is taken from (a column every SR / window Hz), "hop": the samples
    from row to row, and each list of cuts: the rows at which a cry in the map begins and ends}."""
    if path not in _voice_maps:
        with np.load(path) as z:
            v = dict(map=z["map"], window=int(z["window"]), hop=int(z["hop"]))
            for key in z.files:
                if key.endswith("cuts"):
                    v[key] = [(int(a), int(b)) for a, b in z[key]]
        _voice_maps[path] = v
    return _voice_maps[path]


def _frames(x, window, hop):
    """The spectrum of x, window by window: one row for each moment."""
    at = np.arange(window)[None, :] + hop * np.arange(1 + (len(x) - window) // hop)[:, None]
    return np.fft.rfft(x[at] * np.hanning(window + 1)[:-1], axis=1)


def _unframes(z, n, window, hop):
    """The sound whose windows come nearest to these spectra."""
    w = np.hanning(window + 1)[:-1]
    parts = np.fft.irfft(z, window, axis=1) * w
    out = np.zeros(n)
    weight = np.zeros(n)
    for k in range(len(parts)):
        out[k * hop:k * hop + window] += parts[k]
        weight[k * hop:k * hop + window] += w * w
    return out / np.maximum(weight, 1e-3)


def strength_map(x, window, hop, top):
    """The map of a sound's strength up to the pitch `top`, as the table that is kept."""
    z = np.abs(_frames(x, window, hop))[:, :int(top * window / SR) + 1]
    db = 20.0 * np.log10(z / z.max() + 1e-9)
    return np.clip(np.round(255.0 + db * 255.0 / MAP_DB), 0, 255).astype(np.uint8)


def from_map(rng, table, window, hop, stretch=1.0, scale=1.0, rounds=60):
    """A sound that is as strong at every pitch and moment as the map says. The map does not say how
    the waves lie against each other; that is found by trying (Griffin and Lim's way): begin with
    them anywhere, then again and again keep how the overlapping windows agree on them and put the
    map's strength back. stretch draws the sound out in time, scale shifts it in pitch."""
    rows = max(2, int(round(table.shape[0] * stretch)))
    row = np.linspace(0.0, table.shape[0] - 1.0, rows)
    col = np.arange(window // 2 + 1) / scale
    lo = np.floor(row).astype(int)
    hi = np.minimum(lo + 1, table.shape[0] - 1)
    t = table.astype(np.float64)
    t = t[lo] + (t[hi] - t[lo]) * (row - lo)[:, None]
    t = np.array([np.interp(col, np.arange(t.shape[1]), r, right=0.0) for r in t])
    mag = 10.0 ** ((t - 255.0) * MAP_DB / 255.0 / 20.0) * (t > 0.5)
    n = (rows - 1) * hop + window
    z = mag * np.exp(1j * rng.uniform(0.0, TAU, mag.shape))
    out = _unframes(z, n, window, hop)
    last = z
    for _ in range(rounds):
        now = _frames(out, window, hop)
        z = mag * np.exp(1j * np.angle(now + 0.99 * (now - last)))
        last = now
        out = _unframes(z, n, window, hop)
    return out


def _cry(rng, v, cut, rise, fall):
    """One cry out of a voice's map, faded in and out."""
    out = from_map(rng, v["map"][cut[0]:cut[1]], v["window"], v["hop"])
    t = times(len(out))
    return out * _edge(t / rise) * _edge((t[-1] - t) / fall)


def lion_snarl(rng, i):
    """A mountain lion that springs: a hoarse, snarling cry that opens high in the mouth and sinks
    into a rattle, as measured on one. Takes: the first cry, the second, and the two in a row."""
    v = voice_map(LION_VOICE)
    return _cry(rng, v, v["cuts"][i % len(v["cuts"])], 0.012, 0.16)


def growl(rng, i):
    """The bear that comes for you: a long, deep growl from the chest, a steady low voice with a
    rasp on it, as measured on growling grizzly bears."""
    v = voice_map(BEAR_VOICE)
    return _cry(rng, v, v["growl_cuts"][i % len(v["growl_cuts"])], 0.05, 0.22)


def bear_grunt(rng, i):
    """The bear that strikes: a short growl with the blow, as measured: one short one, and the ends
    of the two long ones."""
    v = voice_map(BEAR_VOICE)
    return _cry(rng, v, v["grunt_cuts"][i % len(v["grunt_cuts"])], 0.04, 0.15)


def quack(rng, i):
    """A duck: a few flat, nasal calls, each a little lower and softer than the one before."""
    out = np.zeros(secs(1.6))
    at = 0.02
    f0 = rng.uniform(235.0, 265.0)
    for k in range(int(rng.integers(3, 6))):
        d = 0.17 - 0.012 * k
        n = secs(d)
        u = np.arange(n) / n
        f = f0 * (1.0 - 0.03 * k) * (1.06 - 0.16 * u)
        ph = TAU * np.cumsum(f) / SR
        tone = np.zeros(n)
        for h in range(1, 14):                              # a reedy tone, strongest about 1 and 2.4 kHz
            fh = f * h
            g = (np.exp(-0.5 * (np.log2(fh / 1050.0) / 0.42) ** 2) + 0.6 * np.exp(-0.5 * (np.log2(fh / 2400.0) / 0.35) ** 2)
                 + 0.06) / h ** 0.3
            tone += g * np.sin(h * ph + 0.7 * h)
        rasp = 0.72 + 0.28 * np.sin(TAU * 62.0 * times(n))
        env = np.minimum(1.0, u / 0.08) * np.clip((1.0 - u) / 0.35, 0.0, 1.0) ** 0.8
        put(out, tone * rasp * env, at, 1.0 - 0.13 * k)
        at += d + rng.uniform(0.05, 0.09)
    return far(rng, out[:secs(at + 0.05)], 0.16, 0.5)


def flutter(rng, i):
    """Wings beating on water and air: a duck gets up."""
    n = secs(1.3)
    t = times(n)
    beat = (0.5 + 0.5 * np.sin(TAU * (9.5 + 1.0 * t) * t)) ** 3
    body = hiss(rng, n, 300.0, 3800.0, -3.0)
    env = np.minimum(1.0, t / 0.04) * np.exp(-t / 0.55)
    return body * (0.12 + 0.88 * beat) * env


def _voice(rng, freq, seconds, vowel):
    """One sung note of a man's voice: a buzzing tone shaped by the mouth (the vowel), with a slow
    tremble once it stands."""
    n = secs(seconds)
    t = times(n)
    scoop = 1.0 - 0.035 * np.exp(-t / 0.07)                 # he slides up into the note
    vib = 1.0 + 0.011 * np.sin(TAU * 5.2 * t + rng.uniform(0.0, TAU)) * np.minimum(1.0, t / 0.35)
    ph = TAU * np.cumsum(freq * scoop * vib) / SR
    mouth = {"ah": ((700.0, 1.0, 0.38), (1150.0, 0.6, 0.30), (2600.0, 0.22, 0.25)),
             "oh": ((480.0, 1.0, 0.40), (880.0, 0.5, 0.30), (2500.0, 0.15, 0.25)),
             "oo": ((330.0, 1.0, 0.42), (800.0, 0.25, 0.30), (2300.0, 0.08, 0.25)),
             "mm": ((260.0, 1.0, 0.45), (1100.0, 0.08, 0.30), (2400.0, 0.03, 0.25))}[vowel]
    out = np.zeros(n)
    for h in range(1, int(min(40.0, 5200.0 / freq)) + 1):
        fh = freq * h
        g = sum(a * math.exp(-0.5 * (math.log2(fh / fc) / w) ** 2) for fc, a, w in mouth) + 0.012
        out += g / h ** 0.9 * np.sin(h * ph + 0.09 * h * h)
    breath = hiss(rng, n, 700.0, 3200.0, -4.0) * 0.012
    env = np.minimum(1.0, t / 0.09) * np.clip((seconds - t) / 0.16, 0.0, 1.0)
    return (out / max(rms(out), 1e-9) * 0.25 + breath) * env


def song(rng, i):
    """A man sings to himself by his fire at night: a slow tune without words, a few bars at a time.
    (Steps above or below the D under middle C, how long, and the shape of his mouth.)"""
    tunes = (
        ((0, 0.9, "oh"), (3, 0.45, "ah"), (5, 0.45, "ah"), (7, 1.2, "oh"), (5, 0.45, "ah"), (3, 0.45, "oh"), (5, 0.9, "ah"),
         (2, 0.6, "oh"), (0, 1.7, "oo")),
        ((7, 0.8, "ah"), (5, 0.4, "oh"), (3, 0.4, "oh"), (5, 0.8, "ah"), (7, 0.4, "ah"), (10, 0.9, "oh"), (7, 0.5, "ah"),
         (5, 0.5, "oh"), (3, 0.5, "oh"), (0, 1.8, "mm")),
        ((0, 0.6, "mm"), (0, 0.6, "oo"), (3, 0.6, "oh"), (2, 0.6, "oh"), (0, 0.9, "ah"), (-2, 0.6, "oh"), (-5, 0.6, "oo"),
         (-2, 0.6, "oh"), (0, 1.9, "mm")),
    )
    notes = tunes[i % len(tunes)]
    out = np.zeros(secs(sum(length for _s, length, _v in notes) + 1.0))
    at = 0.0
    for semi, length, vowel in notes:
        put(out, _voice(rng, 146.83 * 2.0 ** (semi / 12.0), length * 1.03, vowel), at, 0.9)
        at += length
    return far(rng, out, 0.10, 0.5)


# ====================================================================== the air of the valley (loops)
def wind(rng, i):
    n = secs(12.0)
    gust = _slow(rng, n, (1, 2, 3, 5, 8))
    out = np.zeros((2, n))
    for ch in range(2):
        own = 0.75 * gust + 0.25 * _slow(rng, n, (2, 3, 7))
        # three layers that overlap widely, so the whole has no steps in it: the body of the wind,
        # the air moving, and the leaves, which are only heard in the gusts
        out[ch] = (hiss(rng, n, 45.0, 900.0, -4.0, 1.2) * (0.55 + 0.45 * own)
                   + hiss(rng, n, 350.0, 3500.0, -3.5, 1.2) * (0.25 + 0.75 * own) * 0.42
                   + hiss(rng, n, 1500.0, 9000.0, -2.0, 1.2) * (0.08 + 0.92 * own ** 2) * 0.24)
    return out


def crickets(rng, i):
    seconds = 8.0
    n = secs(seconds)
    out = np.zeros((2, n))

    def pulse(fc, ms):
        m = secs(ms / 1000.0)
        return np.sin(TAU * fc * times(m)) * np.hanning(m)

    # pitch, pulses in a chirp, seconds between chirps, first chirp, left, right, strength
    for fc, count, period, start, left, right, level in ((4600.0, 3, 0.5, 0.00, 0.85, 0.30, 1.0),
                                                         (5100.0, 4, 0.8, 0.23, 0.25, 0.80, 0.8),
                                                         (4250.0, 2, 1.0, 0.61, 0.60, 0.50, 0.7)):
        p = pulse(fc, 13.0)
        mono = np.zeros(n)
        for k in range(int(round(seconds / period))):
            loud = rng.uniform(0.75, 1.0)
            for j in range(count):
                put_round(mono, p, start + k * period + j / 30.0, loud * level)
        out[0] += mono * left
        out[1] += mono * right
    p = pulse(3900.0, 11.0)                           # one that never stops, further off
    mono = np.zeros(n)
    for k in range(int(seconds * 40)):
        put_round(mono, p, k / 40.0)
    mono *= 0.16 * (0.6 + 0.4 * _slow(rng, n, (1, 3)))
    out[0] += mono * 0.5
    out[1] += mono * 0.7
    for ch in range(2):
        out[ch] += hiss(rng, n, 5500.0, 10000.0) * 0.012
    return out


def lake(rng, i):
    seconds = 10.0
    n = secs(seconds)
    t = times(n)
    waves = np.zeros(n)
    for t0 in (0.5, 2.9, 5.2, 7.8):
        d = (t - t0 - rng.uniform(-0.3, 0.3)) % seconds
        waves += rng.uniform(0.6, 1.0) * _edge(d / 0.35) * np.exp(-np.maximum(d - 0.35, 0.0) / 0.8)
    out = np.zeros((2, n))
    for ch in range(2):
        out[ch] = (hiss(rng, n, 170.0, 1800.0, -3.0) * (0.22 + waves) * 0.8
                   + hiss(rng, n, 1800.0, 8000.0, -2.0) * waves ** 1.5 * 0.35)
    for _ in range(30):
        m = secs(rng.uniform(0.025, 0.05))
        f = rng.uniform(500.0, 1500.0)
        blip = glide(f, f * rng.uniform(1.2, 1.7), m) * swell(m, 0.4)
        at = rng.uniform(0.0, seconds)
        pan = rng.random()
        g = rng.uniform(0.05, 0.16)
        put_round(out[0], blip, at, g * (1.0 - pan))
        put_round(out[1], blip, at, g * pan)
    return out


def fire(rng, i):
    seconds = 8.0
    n = secs(seconds)
    flick = np.clip(0.5 + 0.28 * hiss(rng, n, 1.5, 13.0), 0.0, 1.0)
    out = hiss(rng, n, 40.0, 520.0, -3.0) * (0.7 + 0.3 * _slow(rng, n, (3, 5, 9))) * 0.30
    out += hiss(rng, n, 380.0, 7000.0, -4.0) * (0.35 + 0.65 * flick) * 0.13
    for _ in range(int(seconds * 9.0)):
        tau = rng.uniform(0.0015, 0.007)
        m = secs(tau * 7.0)
        pop = np.sin(TAU * rng.uniform(900.0, 4800.0) * times(m) + rng.uniform(0.0, TAU)) * np.exp(-times(m) / tau)
        amp = min(1.0, 0.10 / max(rng.random(), 1e-6) ** 0.8)       # most are small, a few snap loudly
        put_round(out, pop, rng.uniform(0.0, seconds), amp * 2.6)
    return out


def underwater(rng, i):
    seconds = 6.0
    n = secs(seconds)
    slow = _slow(rng, n, (1, 2, 5))
    out = np.zeros((2, n))
    for ch in range(2):
        out[ch] = hiss(rng, n, 45.0, 700.0, -4.0) * (0.7 + 0.3 * slow)
    for _ in range(14):
        m = secs(rng.uniform(0.04, 0.09))
        f = rng.uniform(160.0, 420.0)
        blip = glide(f, f * 1.5, m) * swell(m, 0.4)
        at = rng.uniform(0.0, seconds)
        pan = rng.random()
        put_round(out[0], blip, at, 0.5 * (1.0 - pan))
        put_round(out[1], blip, at, 0.5 * pan)
    return out


def waterfall(rng, i):
    """Water falling into a pond: a steady, broad rush with a deep body."""
    seconds = 7.0
    n = secs(seconds)
    out = hiss(rng, n, 80.0, 900.0, -2.0) * (0.86 + 0.14 * _slow(rng, n, (2, 3, 7))) * 0.55
    out += hiss(rng, n, 900.0, 9000.0, -3.5) * (0.80 + 0.20 * _slow(rng, n, (5, 9, 13))) * 0.40
    for _ in range(int(seconds * 10.0)):                # single drops and slaps on the stones
        m = secs(rng.uniform(0.02, 0.05))
        f = rng.uniform(300.0, 1100.0)
        put_round(out, glide(f, f * rng.uniform(1.2, 1.6), m) * swell(m, 0.4), rng.uniform(0.0, seconds),
                  rng.uniform(0.03, 0.08))
    return out


def brook(rng, i):
    """A stream over stones: a soft hiss and many small gurgling notes."""
    seconds = 9.0
    n = secs(seconds)
    out = hiss(rng, n, 320.0, 3600.0, -3.0) * (0.60 + 0.40 * _slow(rng, n, (3, 7, 11))) * 0.20
    for _ in range(int(seconds * 15.0)):
        m = secs(rng.uniform(0.02, 0.06))
        f = rng.uniform(450.0, 1900.0)
        put_round(out, glide(f, f * rng.uniform(1.15, 1.6), m) * swell(m, 0.4), rng.uniform(0.0, seconds),
                  rng.uniform(0.04, 0.15))
    return out


def rain(rng, i):
    """A shower on leaves, grass and water: a broad soft hiss, a low murmur under it and countless small taps
    of drops, near and far, all round."""
    seconds = 8.0
    n = secs(seconds)
    out = np.zeros((2, n))
    for ch in range(2):
        out[ch] = (hiss(rng, n, 500.0, 9000.0, -2.5) * (0.85 + 0.15 * _slow(rng, n, (2, 5, 7))) * 0.42
                   + hiss(rng, n, 90.0, 600.0, -2.0) * (0.8 + 0.2 * _slow(rng, n, (3, 4, 9))) * 0.16)
    for _ in range(int(seconds * 200.0)):
        tau = rng.uniform(0.0008, 0.003)
        m = secs(tau * 6.0)
        tap = np.sin(TAU * rng.uniform(1400.0, 6000.0) * times(m) + rng.uniform(0.0, TAU)) * np.exp(-times(m) / tau)
        at = rng.uniform(0.0, seconds)
        pan = rng.random()
        g = rng.uniform(0.02, 0.10) if rng.random() < 0.9 else rng.uniform(0.12, 0.22)    # (a few drops close by)
        put_round(out[0], tap, at, g * (1.0 - pan))
        put_round(out[1], tap, at, g * pan)
    return out


# ====================================================================== the list
# name, how many different takes, the maker, True for a loop
SOUNDS = (
    ("step_grass", 6, step_grass, False), ("step_stone", 5, step_stone, False), ("step_water", 3, step_water, False),
    ("step_grass_soft", 5, step_grass_soft, False), ("step_stone_soft", 4, step_stone_soft, False),
    ("step_water_soft", 3, step_water_soft, False),
    ("land", 2, land, False), ("jump", 2, jump, False),
    ("swing_light", 3, swing_light, False), ("swing_heavy", 2, swing_heavy, False), ("whirl", 3, whirl, False),
    ("hit_flesh", 3, hit_flesh, False), ("hit_wood", 3, hit_wood, False), ("hit_stone", 2, hit_stone, False),
    ("hit_ground", 2, hit_ground, False), ("punch", 2, punch, False), ("clang", 3, clang, False),
    ("hurt", 2, hurt, False), ("body_fall", 2, body_fall, False),
    ("bow_draw", 2, bow_draw, False), ("bow_shot", 3, bow_shot, False), ("arrow_pass", 2, arrow_pass, False),
    ("arrow_wood", 2, arrow_wood, False), ("arrow_ground", 2, arrow_ground, False),
    ("arrow_stone", 2, arrow_stone, False), ("arrow_flesh", 2, arrow_flesh, False),
    ("splash", 2, splash, False), ("skip", 3, skip, False), ("pickup", 3, pickup, False), ("coins", 2, coins, False), ("eat", 2, eat, False),
    ("drink", 1, drink, False), ("chest", 1, chest, False), ("sizzle", 1, sizzle, False),
    ("blast", 2, blast, False),
    ("glass_break", 3, glass_break, False), ("ignite", 2, ignite, False), ("scream", 4, scream, False),
    ("firework", 3, firework, False), ("rocket_launch", 2, rocket_launch, False), ("rocket_fuse", 2, rocket_fuse, False),
    ("whet", 1, whet, False),
    ("ui_click", 1, ui_click, False), ("ui_open", 2, ui_open, False), ("drum", 1, drum, False),
    ("lute_intro", 1, lute_intro, False), ("lute_win", 1, lute_win, False), ("flute", 3, flute, False),
    ("bird_tit", 3, bird_tit, False), ("bird_finch", 3, bird_finch, False), ("bird_black", 4, bird_black, False),
    ("bird_warble", 3, bird_warble, False), ("cuckoo", 1, cuckoo, False), ("woodpecker", 2, woodpecker, False),
    ("owl", 3, owl, False), ("owl_deep", 2, owl_deep, False), ("owl_kewick", 2, owl_kewick, False),
    ("owl_tawny", 2, owl_tawny, False), ("owl_little", 2, owl_little, False),
    ("croak", 4, croak, False), ("hoof", 3, hoof, False), ("paw", 3, paw, False), ("grunt", 4, grunt, False), ("snort", 2, snort, False), ("pig_snore", 3, pig_snore, False), ("coo", 3, coo, False), ("kak", 2, kak, False),
    ("spell", 2, spell, False),
    ("growl", 2, growl, False), ("eagle", 2, eagle, False), ("howl", 3, howl, False),
    ("wolf_growl", 3, wolf_growl, False), ("wolf_snarl", 2, wolf_snarl, False), ("lion_snarl", 3, lion_snarl, False),
    ("bear_grunt", 3, bear_grunt, False),
    ("quack", 3, quack, False), ("flutter", 2, flutter, False), ("song", 3, song, False), ("snore", 3, snore, False), ("bark", 3, bark, False), ("pant", 2, pant, False), ("sniff", 3, sniff, False),
    ("croak", 4, croak, False), ("buzz", 3, buzz, False), ("heron", 3, heron, False),
    ("wind", 1, wind, True), ("crickets", 1, crickets, True), ("lake", 1, lake, True), ("fire", 1, fire, True),
    ("underwater", 1, underwater, True), ("waterfall", 1, waterfall, True), ("brook", 1, brook, True),
    ("rain", 1, rain, True),
)


def make(name, take=0):
    """One finished sound as numbers between -1 and 1: (samples,) or, in stereo, (2, samples)."""
    for key, takes, maker, loop in SOUNDS:
        if key == name:
            rng = np.random.default_rng(zlib.crc32(name.encode("utf-8")) + 7919 * take)
            data = top(maker(rng, take))
            return data if loop else ends(data)
    raise KeyError(name)


# ====================================================================== the files
def cache_folder():
    """The folder name carries a hash of this file, so the sounds are made again when it changes."""
    here = os.path.abspath(__file__)
    md5 = hashlib.md5()
    for path in (here, WOLF_VOICE, LION_VOICE, BEAR_VOICE):     # (and when the measured voices do)
        with open(path, "rb") as f:
            md5.update(f.read())
    h = md5.hexdigest()[:12]
    base = os.path.join(os.path.dirname(os.path.dirname(here)), "cache")
    return base, os.path.join(base, "sounds_" + h)


def cache_ready():
    return os.path.isfile(os.path.join(cache_folder()[1], "index.json"))


def write_wav(path, data):
    pcm = (np.clip(data, -1.0, 1.0) * 32767.0).astype("<i2")
    if pcm.ndim == 2:
        pcm = np.ascontiguousarray(pcm.T)
    with wave.open(path, "wb") as w:
        w.setnchannels(1 if data.ndim == 1 else 2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def read_wav(path):
    with wave.open(path, "rb") as w:
        ch = w.getnchannels()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float64) / 32767.0
    return data if ch == 1 else data.reshape(-1, ch).T


def build_steps():
    """Make every sound and write it to the cache. Yields (done, total) after each file, so a
    loading screen can move along."""
    base, folder = cache_folder()
    tmp = folder + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    total = sum(s[1] for s in SOUNDS)
    done = 0
    index = {}
    for name, takes, _maker, loop in SOUNDS:
        entry = {"files": [], "db": [], "seconds": [], "loop": loop, "stereo": False}
        for take in range(takes):
            data = make(name, take)
            fname = "%s_%d.wav" % (name, take)
            write_wav(os.path.join(tmp, fname), data)
            entry["files"].append(fname)
            entry["db"].append(round(loudness(data, loop), 2))
            entry["seconds"].append(round(data.shape[-1] / SR, 3))
            entry["stereo"] = data.ndim == 2
            done += 1
            yield done, total
        index[name] = entry
    with open(os.path.join(tmp, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=1)
    for old in os.listdir(base):                  # older sets are of no use any more
        if old.startswith("sounds_") and os.path.join(base, old) != tmp:
            shutil.rmtree(os.path.join(base, old), ignore_errors=True)
    os.rename(tmp, folder)


def load_index():
    """(folder, index) of the finished sounds; they are made first if they are not there yet."""
    if not cache_ready():
        for _ in build_steps():
            pass
    folder = cache_folder()[1]
    with open(os.path.join(folder, "index.json"), "r", encoding="utf-8") as f:
        return folder, json.load(f)
