"""Measure DXGI capture rate independently of the daemon's own bookkeeping.

The daemon counts a frame as "fresh" from DXCam's producer timestamp. If that
classification is wrong, the reported 1-3 fresh/s during fullscreen video would
be a measurement artefact rather than a real capture stall. This probe counts
both: timestamp-advances AND actual pixel changes on the sampled edge band.
"""
import sys
import time

import numpy as np

import dxcam


def find_output(width=5120, height=1440):
    import re
    info = dxcam.output_info()
    m = re.search(rf"Device\[0\] Output\[(\d+)\]: Res:\({width},\s*{height}\)", info)
    return int(m.group(1)) if m else 0


def main(seconds=20, target=60):
    idx = find_output()
    cam = dxcam.create(output_idx=idx, output_color="BGRA")
    cam.start(target_fps=target, video_mode=True)
    print(f"output_idx={idx} target_fps={target} mereny cas={seconds}s", flush=True)

    polls = 0
    ts_adv = 0
    px_changed = 0
    last_ts = None
    last_sig = None
    t0 = time.time()
    try:
        while time.time() - t0 < seconds:
            got = cam.get_latest_frame(with_timestamp=True)
            polls += 1
            if got is None:
                continue
            frame, ts = got
            if last_ts is None or ts != last_ts:
                ts_adv += 1
            last_ts = ts
            # cheap but real content signature: coarse grid means
            small = frame[::90, ::160, :3].astype(np.int32)
            sig = small.sum(axis=2)
            if last_sig is None or not np.array_equal(sig, last_sig):
                px_changed += 1
            last_sig = sig
            time.sleep(1.0 / (target * 1.5))
    finally:
        try:
            cam.stop()
            cam.release()
        except Exception:
            pass

    dt = time.time() - t0
    print(f"polls          = {polls}        ({polls/dt:.1f}/s)")
    print(f"timestamp_adv  = {ts_adv}        ({ts_adv/dt:.1f}/s)   <- co pocita appka")
    print(f"pixel_changed  = {px_changed}        ({px_changed/dt:.1f}/s)   <- realna zmena obsahu")
    if ts_adv and px_changed > ts_adv * 2:
        print("VERDIKT: DXGI dodava viac novych obrazov, nez appka povazuje za fresh -> chyba klasifikacie")
    elif px_changed < 5:
        print("VERDIKT: obsah sa realne nemeni -> DXGI stall, nie chyba klasifikacie")
    else:
        print("VERDIKT: timestamp a pixel-zmena sa priblizne zhoduju")
    return 0


if __name__ == "__main__":
    secs = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    tgt = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    raise SystemExit(main(secs, tgt))
