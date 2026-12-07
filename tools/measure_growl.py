"""Measures recorded growls for the game and writes game/wolfvoice.npz. The game plays no
recording: it keeps these measurements and rebuilds the sound from noise (game/soundgen.py,
wolf_growl and wolf_snarl).

For each kind of sound two things are measured:
  the throat   the long-term spectrum of the whole recording, finely (36 steps an octave):
               which frequencies ring
  the strikes  for each take, the sound with that ringing taken out again, as its strength in
               eight broad bands, 800 times a second (0 .. 255 for -66 .. 0 dB)

The recordings (from freesound.org, as 44.1 kHz mono WAV files; they are not part of the game):
  growl  "21_Lobo_gruñendo.wav" by JoseAgudelo, https://freesound.org/s/472401/, CC0
  snarl  "Wolf & Dog Aggressive" by EminYILDIRIM, https://freesound.org/s/547368/, CC BY 4.0

    python tools/measure_growl.py growl.wav snarl.wav
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from game import soundgen as sg

# the parts of each recording that become the takes, in seconds
TAKES = {"growl": ((0.05, 2.55), (5.75, 8.30), (2.65, 5.10)), "snarl": ((0.05, 1.22),)}


def throat(x, window=4096):
    """(frequencies, dB): the long-term spectrum of x on a fine, even scale of pitch."""
    frames = np.array([x[a:a + window] * np.hanning(window) for a in range(0, len(x) - window, window // 4)])
    power = (np.abs(np.fft.rfft(frames, axis=1)) ** 2).mean(axis=0)
    k = np.hanning(7)
    power = np.convolve(power, k / k.sum(), "same")
    f = np.fft.rfftfreq(window, 1.0 / sg.SR)
    grid = 40.0 * 2.0 ** (np.arange(0, int(36 * np.log2(12000.0 / 40.0))) / 36.0)
    db = 10.0 * np.log10(np.interp(grid, f, power) + 1e-20)
    return grid.astype(np.float32), np.maximum(db - db.max(), -60.0).astype(np.float32)


def main(paths):
    out = {}
    for kind, path in zip(("growl", "snarl"), paths):
        x = sg.read_wav(path)
        x = x if x.ndim == 1 else x.mean(axis=0)
        x = x / np.abs(x).max()
        thr = throat(x)
        out[kind + "_f"], out[kind + "_db"] = thr
        for k, (t0, t1) in enumerate(TAKES[kind]):
            part = x[int(t0 * sg.SR):int(t1 * sg.SR)]
            bands = sg.strike_bands(sg.through_throat(part, thr, inverse=True))
            db = 20.0 * np.log10(bands / bands.max() + 1e-9)
            out["%s_take%d" % (kind, k)] = np.clip(np.round(255.0 + db * 255.0 / sg.STRIKE_DB), 0, 255).astype(np.uint8)
            print("%s take %d: %.2f s, table %s" % (kind, k, t1 - t0, out["%s_take%d" % (kind, k)].shape))
    np.savez_compressed(sg.WOLF_VOICE, **out)
    print("written", sg.WOLF_VOICE, os.path.getsize(sg.WOLF_VOICE), "bytes")


if __name__ == "__main__":
    main(sys.argv[1:3])
