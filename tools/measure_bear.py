"""Measures recorded bears for the game and writes game/bearvoice.npz. The game plays no recording:
it keeps this measurement and builds the sounds from it (game/soundgen.py, growl and bear_grunt).

What is measured is a map of the sound's strength: at each pitch (every 21.5 Hz up to 3 kHz), 86
times a second (0 .. 255 for -60 .. 0 dB). How the waves lie against each other is not kept; the
game finds that itself. Only two stretches of the recording are measured, 6.4 seconds in all.

The recording (as a 44.1 kHz mono WAV file; it is not part of the game):
  "Grizzly Bear growl eating", grizzly bears in Yellowstone National Park, recorded by the
  U.S. National Park Service (public domain), from https://freesound.org/s/519599/ (Nivatius, CC0)

    python tools/measure_bear.py bears.wav
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from game import soundgen as sg

WINDOW, HOP, TOP = 2048, 512, 3000.0
PIECES = ((9.50, 12.22), (24.58, 28.30))            # the stretches of the recording that are measured, in seconds
GROWLS = ((25.55, 28.30), (9.50, 12.22))            # the takes of the long growl ...
GRUNTS = ((24.58, 25.62), (11.10, 12.22), (27.20, 28.30))   # ... and of the short one: one short growl, and the ends of the long ones


def main(path):
    x = sg.read_wav(path)
    x = x if x.ndim == 1 else x.mean(axis=0)
    x = sg.spectral(x, lambda f: sg.band_gain(f, 55.0, 12000.0, 0.3))      # (the wind rumbles under 40 Hz)
    tables, first = [], []
    for a, b in PIECES:
        part = x[int(a * sg.SR):int(b * sg.SR)]
        first.append(sum(len(t) for t in tables))
        tables.append(sg.strength_map(part / np.abs(part).max(), WINDOW, HOP, TOP))

    def rows(a, b):
        """The rows of the map that hold the recording from a to b."""
        k = next(i for i, (p0, p1) in enumerate(PIECES) if p0 <= a and b <= p1)
        at = lambda t: min(int(round((t - PIECES[k][0]) * sg.SR / HOP)), len(tables[k]))
        return first[k] + at(a), first[k] + at(b)

    table = np.concatenate(tables)
    np.savez_compressed(sg.BEAR_VOICE, map=table, window=WINDOW, hop=HOP,
                        growl_cuts=np.array([rows(a, b) for a, b in GROWLS], dtype=np.int32),
                        grunt_cuts=np.array([rows(a, b) for a, b in GRUNTS], dtype=np.int32))
    print("map %s, growls at rows %s, grunts at rows %s" % (table.shape, [rows(a, b) for a, b in GROWLS], [rows(a, b) for a, b in GRUNTS]))
    print("written", sg.BEAR_VOICE, os.path.getsize(sg.BEAR_VOICE), "bytes")


if __name__ == "__main__":
    main(sys.argv[1])
