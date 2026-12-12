"""Does WinRT Graphics Capture see video that DXGI Desktop Duplication misses?

DXGI measured 0.2 pixel-changes/s while a video played fullscreen, i.e. the
video lives in an overlay plane outside desktop composition. WinRT capture is
supposed to include those planes. This probe counts real pixel changes the same
way the DXGI probe did, so the two numbers are directly comparable.
"""
import sys
import threading
import time

import numpy as np
from windows_capture import WindowsCapture


def main(seconds=20):
    stats = {"frames": 0, "changed": 0, "last": None, "shape": None}
    done = threading.Event()
    t0 = time.time()

    capture = WindowsCapture(cursor_capture=False, draw_border=False, monitor_index=1)

    @capture.event
    def on_frame_arrived(frame, capture_control):
        stats["frames"] += 1
        buf = frame.frame_buffer
        stats["shape"] = buf.shape
        small = buf[::90, ::160, :3].astype(np.int32)
        sig = small.sum(axis=2)
        if stats["last"] is None or not np.array_equal(sig, stats["last"]):
            stats["changed"] += 1
        stats["last"] = sig
        if time.time() - t0 >= seconds:
            capture_control.stop()

    @capture.event
    def on_closed():
        done.set()

    control = capture.start_free_threaded()
    time.sleep(seconds + 2)
    try:
        control.stop()
    except Exception:
        pass
    done.wait(timeout=5)

    dt = time.time() - t0
    print(f"shape          = {stats['shape']}")
    print(f"frames         = {stats['frames']}        ({stats['frames']/dt:.1f}/s)")
    print(f"pixel_changed  = {stats['changed']}        ({stats['changed']/dt:.1f}/s)   <- realna zmena obsahu")
    if stats["changed"] / max(dt, 1e-6) > 5:
        print("VERDIKT: WinRT VIDI video -> DXGI treba nahradit WinRT capture")
    else:
        print("VERDIKT: WinRT tiez nevidi -> pricina nie je v capture API")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 20))
