"""Probe the live daemon while a video plays in the foreground.

Logs active_bounds and per-zone variance, and stores preview snapshots, so a
pillarbox misdetection (16:9 content letterboxed on a 32:9 panel) becomes
visible instead of being inferred. Earlier probes only logged aggregate colour,
which cannot distinguish "sampling black bars" from "content is static".
"""
import base64
import json
import os
import sys
import time
import urllib.request

API = "http://127.0.0.1:8765/api/state"
ROOT = r"C:\Users\Zolo_lenovo\projects\evnia-vlc-ambiglow\captures"
LOG = os.path.join(ROOT, "video_probe.log")
SHOT_DIR = os.path.join(ROOT, "video_shots")


def state():
    with urllib.request.urlopen(API, timeout=4) as fh:
        return json.loads(fh.read())["state"]


def main(seconds=90, countdown=12):
    os.makedirs(SHOT_DIR, exist_ok=True)
    rows = []
    for i in range(countdown, 0, -1):
        print(f"start za {i}s - prepni video na fullscreen", flush=True)
        time.sleep(1)

    prev_fresh = None
    prev_leds = None
    shots = 0
    t0 = time.time()
    while time.time() - t0 < seconds:
        stamp = round(time.time() - t0, 1)
        try:
            s = state()
        except Exception as exc:
            rows.append(f"{stamp:>5}s API_DOWN {exc}")
            time.sleep(1.0)
            continue

        leds = s.get("leds") or [[0, 0, 0]]
        # How much did the LED frame actually move since the last sample?
        if prev_leds and len(prev_leds) == len(leds):
            delta = sum(abs(a - b) for pa, pb in zip(leds, prev_leds) for a, b in zip(pa, pb))
        else:
            delta = -1
        prev_leds = [list(px) for px in leds]

        fresh = s.get("capture_fresh_frames", 0)
        d_fresh = "-" if prev_fresh is None else fresh - prev_fresh
        prev_fresh = fresh

        edge = leds[3:21]          # top strip
        side = leds[0:3] + leds[21:24]
        e_sum = sum(sum(p) for p in edge)
        s_sum = sum(sum(p) for p in side)

        rows.append(
            f"{stamp:>5}s bounds={str(s.get('active_bounds')):<14} "
            f"fg={str(s.get('fg_proc'))[:18]:<18} mode={str(s.get('mode')):<7} "
            f"dfresh={str(d_fresh):<4} LEDdelta={delta:<6} top={e_sum:<6} sides={s_sum:<6}"
        )

        b64 = s.get("preview_jpg_b64") or ""
        if b64 and shots < 6 and stamp > countdown * 0 + 3 and int(stamp) % 12 == 0:
            p = os.path.join(SHOT_DIR, f"shot_{int(stamp):03d}.jpg")
            if not os.path.exists(p):
                with open(p, "wb") as fh:
                    fh.write(base64.b64decode(b64))
                shots += 1
        time.sleep(1.0)

    text = "\n".join(rows)
    with open(LOG, "w", encoding="utf-8") as fh:
        fh.write(text + "\n")
    print(text)
    print(f"\nsnapshoty: {shots} v {SHOT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 90))
