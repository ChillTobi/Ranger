"""Run every test script, each in its own process, and report."""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = ["test_tower.py", "test_input.py", "test_devices.py", "test_movement.py", "test_play.py", "test_combat.py",
         "test_edges.py", "test_daynight.py", "test_rules.py", "test_items.py", "test_round3.py", "test_round4.py",
         "test_round5.py", "test_round6.py", "test_round7.py", "test_round8.py", "test_round9.py", "test_round10.py", "test_round11.py", "test_round12.py", "test_beyond.py", "test_beyond2.py", "test_farm.py", "test_travel.py", "test_camp.py", "test_wild.py", "test_wolfmodel.py", "test_filemodels.py", "test_map.py", "test_sound.py", "test_audio.py", "test_views.py", "test_voices.py"]


def main():
    failed = []
    for name in TESTS:
        t0 = time.time()
        proc = subprocess.run([sys.executable, os.path.join(HERE, name)], capture_output=True, text=True, cwd=HERE)
        lines = [ln for ln in proc.stdout.splitlines() if ln.startswith(("ok ", "FAIL", "FAILS"))]
        bad = [ln for ln in lines if ln.startswith("FAIL ")]
        checks = sum(1 for ln in lines if ln.startswith(("ok ", "FAIL ")))
        ok = proc.returncode == 0 and not bad and any(ln.startswith("FAILS: 0") for ln in lines)
        print("%-20s %s  (%d checks, %.0f s)" % (name, "passed" if ok else "FAILED", checks, time.time() - t0))
        for ln in bad:
            print("    " + ln)
        if not ok:
            failed.append(name)
            if not bad:
                tail = (proc.stderr or proc.stdout).strip().splitlines()[-12:]
                for ln in tail:
                    print("    " + ln)
    print("screenshots are in", os.path.join(HERE, "out"))
    print("all passed" if not failed else "failed: " + ", ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
