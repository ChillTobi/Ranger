"""Measures a recorded mountain lion for the game and writes game/lionvoice.npz. The game plays no
recording: it keeps this measurement and builds the sound from it (game/soundgen.py, lion_snarl).

What is measured is a map of the sound's strength: at each pitch (every 43 Hz up to 6 kHz), 172 times
a second (0 .. 255 for -60 .. 0 dB). How the waves lie against each other is not kept; the game finds
that itself.

The recording (from freesound.org, as a 44.1 kHz mono WAV file; it is not part of the game):
  "mountain lion growl" by redaxoid, https://freesound.org/s/881060/, CC0

    python tools/measure_lion.py lion.wav
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from game import soundgen as sg

WINDOW, HOP, TOP = 1024, 256, 6000.0                # a column every 43 Hz up to 6 kHz, a row 172 times a second
START = 0.14                                        # the recording is silent before this, in seconds
CRIES = ((0.0, 0.84), (0.84, 1.79), (0.0, 1.79))    # the takes, in seconds after START: two cries, and both


def main(path):
    x = sg.read_wav(path)
    x = x if x.ndim == 1 else x.mean(axis=0)
    x = x[int(START * sg.SR):]
    table = sg.strength_map(x / np.abs(x).max(), WINDOW, HOP, TOP)
    rows = lambda t: min(int(round(t * sg.SR / HOP)), len(table))
    cuts = np.array([(rows(a), rows(b)) for a, b in CRIES], dtype=np.int32)
    np.savez_compressed(sg.LION_VOICE, map=table, cuts=cuts, window=WINDOW, hop=HOP)
    print("map %s, cries at rows %s" % (table.shape, cuts.tolist()))
    print("written", sg.LION_VOICE, os.path.getsize(sg.LION_VOICE), "bytes")


if __name__ == "__main__":
    main(sys.argv[1])
