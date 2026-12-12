"""Log the daemon's live state once a second so a fullscreen capture loss is visible.

Why: every earlier measurement was taken while the chat window had focus, so a
capture/transport failure that only happens during exclusive fullscreen playback
could never show up. Run this, go fullscreen, come back, then read the log.
"""
import json
import sys
import time
import urllib.request

API = "http://127.0.0.1:8765/api/state"
OUT = r"C:\Users\Zolo_lenovo\projects\evnia-vlc-ambiglow\captures\fullscreen_probe.log"


def state():
    with urllib.request.urlopen(API, timeout=4) as fh:
        return json.loads(fh.read())["state"]


def main(seconds=75):
    rows = []
    prev_fresh = None
    t0 = time.time()
    while time.time() - t0 < seconds:
        stamp = round(time.time() - t0, 1)
        try:
            s = state()
        except Exception as exc:  # API dead is itself the finding
            rows.append(f"{stamp:>5}s  API_DOWN  {type(exc).__name__}: {exc}")
            time.sleep(1.0)
            continue
        leds = s.get("leds") or [[0, 0, 0]]
        r = sum(px[0] for px in leds)
        g = sum(px[1] for px in leds)
        b = sum(px[2] for px in leds)
        dom = "R" if r >= max(g, b) else ("G" if g >= b else "B")
        fresh = s.get("capture_fresh_frames", 0)
        d_fresh = "-" if prev_fresh is None else fresh - prev_fresh
        prev_fresh = fresh
        rows.append(
            f"{stamp:>5}s  mode={s.get('mode'):<8} fps={s.get('fps'):<6} "
            f"dfresh={d_fresh:<5} fg={str(s.get('fg_proc'))[:22]:<22} "
            f"R={r:<5} G={g:<5} B={b:<5} dom={dom}  cap={str(s.get('capture'))[:24]:<24} "
            f"hw={str(s.get('hardware'))[:34]}"
        )
        time.sleep(1.0)

    text = "\n".join(rows)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 75))
