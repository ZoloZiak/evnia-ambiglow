# Controlled compositor source: validated for this session

Run ` .venv\Scripts\python.exe spikes\controlled-source\measure.py` from the repo root while Film is active. The script checks for the physical 5120×1440 output, counts production API samples only at phase boundaries and animates a low-contrast 48×16 no-activate stripe, synchronized with DwmFlush. No screen recording, second capture or profile changes.

| Phase | Seconds | Draws | New producer timestamps | Repeat | New/s |
|---|---:|---:|---:|---:|---:|
| Before fixture | 12.08 | 0 | 41 | 282 | 3.39 |
| Moving stripe | 60.00 | 2400 | 1574 | 15 | 26.23 |
| After fixture | 12.09 | 0 | 78 | 239 | 6.45 |

Verdict: sustained average fresh source delivery above 24/s during controlled desktop updates, without restarting the daemon. Phase-end status reported last 44-zone USB write confirmed. No evidence of a hard 13.55 Hz DXCam ceiling. This does not measure decoder output, film motion integrity, worst-window FPS, physical LED latency, or prove the cause of earlier 1.8 fps episodes. Next: isolated scene-memory pan/return/cut fixture before touching the working default.
