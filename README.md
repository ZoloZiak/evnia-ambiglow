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

The native WinUSB and Magnification bindings are intentionally conservative in this first public architecture pass. The GUI, rule engine, migration, protocol chunking, and graceful no-hardware behavior are ready; production capture backends can be added behind the interfaces without changing profiles.
