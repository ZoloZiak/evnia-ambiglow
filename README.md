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

The implemented paths are real: foreground executable/title detection uses Windows ctypes, the runtime evaluates profiles on a background thread, and GUI Start/Stop/Test invoke the runtime and report unavailable hardware. The WinUSB class loads native DLLs defensively but device enumeration/control transfer still requires validating the monitor's interface and endpoint descriptors on hardware. Magnification uses `MagInitialize`/`MagGetFullscreenColorEffect` when available; otherwise identity color is returned. VLC/f.lux/video capture remain optional boundaries and are not bundled.
