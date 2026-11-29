# Evnia Ambiglow

Universal Windows desktop controller for the Philips Evnia 49M2C8900 (44 LEDs). VLC is an optional adapter, not a requirement. Profiles can target any executable and optionally a window title, with priority-based modes: off, static, direct, video, and ambient.

## Quick start

```text
python -m evnia_ambiglow
python -m unittest discover -v
```

The Tkinter GUI stores user settings in the platform user profile, never in the repository. Hardware is optional: unavailable WinUSB devices fail safely and the GUI remains usable.

## Architecture

- `evnia_ambiglow.core`: profiles/rules, migration, provider-neutral color chain, verified five-chunk LED protocol.
- `transport`: isolated WinUSB transport seam for VID 0CF2 / PID B201.
- `adapters`: generic capture/foreground seams and VLC example adapter.
- `color`: Windows Magnification API primary path and optional f.lux fallback.
- `__main__`: standard-library Tkinter desktop GUI.

The original prototype files are retained as historical reference but are not imported by the application.

## Limitations

The implemented paths are real: foreground executable/title detection uses Windows ctypes, the runtime evaluates profiles on a background thread, and GUI Start/Stop/Test invoke the runtime and report unavailable hardware. WinUSB now enumerates the standard USB device interface, filters VID/PID, opens the path, initializes WinUSB, sends the five vendor control transfers, and frees both handles. `static` and `off` are fully supported. `direct`, `video`, and `ambient` use the optional capture-to-44-LED sampler; install `numpy` for array frames and `dxcam` for Windows desktop capture (`python -m pip install numpy dxcam`). Without dxcam, live modes report the provider reason while the GUI remains usable.

## Capture and profiles

Capture is provider-neutral: any object with `available`, `reason`, and `capture()` can supply an RGB or BGRA frame. The sampler maps 24 perimeter positions (with the top-center gap) and 20 configurable rear/center positions, then applies brightness, gamma, black-floor, and smoothing before sending 132 RGB bytes. Profiles target arbitrary executable names and optional window-title text; VLC and f.lux are optional examples, not requirements.
