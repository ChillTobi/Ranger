"""Ranger - a small first person medieval fantasy game.

Start it with:  python Ranger.py
Needs Python 3.9+, panda3d and numpy (see requirements.txt)."""
import sys


def _check():
    missing = []
    for name, pip in (("numpy", "numpy"), ("panda3d", "panda3d")):
        try:
            __import__(name)
        except ImportError:
            missing.append(pip)
    if missing:
        print("Ranger needs these Python packages: " + ", ".join(missing))
        print("Install them with:  python -m pip install " + " ".join(missing))
        return False
    return True


if __name__ == "__main__":
    if not _check():
        sys.exit(1)
    from game.app import main
    main()
