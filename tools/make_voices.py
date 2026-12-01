"""Speak the lines of game/voices.py into Ranger/voices with Piper, an offline speech engine.

The game does not need Piper: it only reads the finished files. This script is run once after a
line was changed or added:

    pip install piper-tts
    python tools/make_voices.py                     # only lines that are missing or changed
    python tools/make_voices.py --all               # every line again
    python tools/make_voices.py --models DIR        # where the voice models are (default: Ranger/cache/piper)

A missing voice model is downloaded into the models folder (about 60 MB each)."""
import argparse
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from game import soundgen, voices          # noqa: E402

SR = soundgen.SR


def resample(x, sr_from, sr_to):
    """Band-limited change of the sample rate (Fourier method, in one piece: the lines are short)."""
    from scipy.signal import resample_poly
    from math import gcd
    g = gcd(int(sr_from), int(sr_to))
    return resample_poly(x, int(sr_to) // g, int(sr_from) // g)


def trim(x, sr, floor_db=-45.0):
    """Cut the silence before and after the words, keeping a breath of it."""
    a = np.abs(x)
    w = max(1, int(sr * 0.01))
    env = np.convolve(a, np.ones(w) / w, mode="same")
    loud = np.nonzero(env > np.max(env) * 10.0 ** (floor_db / 20.0))[0]
    if len(loud) == 0:
        return x
    lo = max(0, loud[0] - int(sr * 0.04))
    hi = min(len(x), loud[-1] + int(sr * 0.12))
    return x[lo:hi]


def speak(voice, text, how):
    from piper import SynthesisConfig
    pitch = how.get("pitch", 1.0)
    # spoken faster by the pitch, then slowed by it again in the resampling: lower, same pace
    cfg = SynthesisConfig(length_scale=how["length_scale"] * pitch, noise_scale=how["noise_scale"],
                          noise_w_scale=how["noise_w_scale"])
    sr = voice.config.sample_rate
    parts = []
    gap = np.zeros(int(sr * how["pause"]))
    for chunk in voice.synthesize(text, cfg):
        a = chunk.audio_int16_array.astype(np.float64) / 32767.0
        if parts:
            parts.append(gap)
        parts.append(trim(a, sr))
    x = np.concatenate(parts)
    x = resample(x, sr * pitch, SR)
    x = trim(x, SR)
    fade = int(SR * 0.01)
    x[:fade] *= np.linspace(0.0, 1.0, fade)
    x[-fade:] *= np.linspace(1.0, 0.0, fade)
    return x * (0.89 / max(1e-9, np.max(np.abs(x))))       # peak at -1 dB


def model_path(models, name):
    path = os.path.join(models, name + ".onnx")
    if not os.path.isfile(path):
        os.makedirs(models, exist_ok=True)
        subprocess.check_call([sys.executable, "-m", "piper.download_voices", name, "--data-dir", models])
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="speak every line again")
    ap.add_argument("--models", default=os.path.join(HERE, "cache", "piper"))
    ap.add_argument("--who", default=None, help="only this person")
    args = ap.parse_args()
    from piper import PiperVoice

    os.makedirs(voices.FOLDER, exist_ok=True)
    index_file = os.path.join(voices.FOLDER, "index.json")
    try:
        with open(index_file, "r", encoding="utf-8") as f:
            index = json.load(f)
    except (OSError, ValueError):
        index = {}
    for who, lines in voices.LINES.items():
        if args.who and who != args.who:
            continue
        how = voices.SPEAKERS[who]
        voice = None
        have = index.setdefault(who, {})
        for key in list(have):
            if key not in lines:                    # a line that was taken out
                old = os.path.join(voices.FOLDER, have.pop(key)["file"])
                if os.path.isfile(old):
                    os.remove(old)
        for key, text in lines.items():
            e = have.get(key)
            fname = "%s_%s.wav" % (who, key)
            if not args.all and e and e.get("text") == text and e.get("how") == how \
                    and os.path.isfile(os.path.join(voices.FOLDER, fname)):
                continue
            if voice is None:
                voice = PiperVoice.load(model_path(args.models, how["model"]))
            x = speak(voice, text, how)
            soundgen.write_wav(os.path.join(voices.FOLDER, fname), x)
            have[key] = {"file": fname, "text": text, "how": how, "db": round(soundgen.loudness(x), 2),
                         "seconds": round(len(x) / SR, 2)}
            print("%-8s %-8s %5.1f s  %s" % (who, key, len(x) / SR, text))
    with open(index_file, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=1)


if __name__ == "__main__":
    main()
