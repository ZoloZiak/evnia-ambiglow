# Evnia Ambiglow

A small Windows desktop controller for the rear lighting of the Philips Evnia 49M2C8900.

> **Handoff status:** the Tkinter app and its 25-test suite work, but the direct Python WinUSB path currently fails at `WinUsb_Initialize`. The known working reference path is Philips Precision Center / Chromium-Electron → `EvniaServe.exe` → `http://localhost:10010/EvniaHub` → WinUSB. The next implementation phase is the own-app `VendorHubBackend`; do not claim hardware functionality from unit tests alone. See [AGENT_HANDOFF.md](AGENT_HANDOFF.md) and [docs/TODO.md](docs/TODO.md).

The monitor exposes 44 individually addressable RGB zones over its USB interface. This project turns that undocumented interface into a configurable lighting engine: choose a program, assign it a mode, and let the monitor react to the active window or to the captured desktop.

## What it does

The app watches the active Windows window and selects the highest-priority matching profile. A profile can match any executable and, optionally, text in its window title. That means the same engine can use one behavior for a game, another for a browser, a fixed color for work, and no lighting at all for a particular application.

Available modes are:

- **Off** – turn the rear lighting off.
- **Static** – display a configured color on all zones.
- **Direct** – derive zone colors from the captured desktop.
- **Video** – use the same capture pipeline for video playback or any other visual source.
- **Ambient** – use a broad, calmer color wash instead of sharp edge accents.

The engine is application-agnostic. A media player, game, browser, editor, or any other Windows program is just another profile match.

## Hardware

This project targets the **Philips Evnia 49M2C8900**:

- USB vendor ID: `0x0CF2`
- USB product ID: `0xB201`
- 44 RGB zones
- WinUSB vendor control transfers

The LED layout follows the physical numbering observed on the monitor:

```text
0..2    right edge, bottom -> top
3..11   top edge, right -> centre-right
         physical gap
12..20  top edge, centre-left -> left
21..23  left edge, top -> bottom
24..43  rear-facing centre bar, top -> bottom
```

The rear centre bar samples a configurable horizontal span of the image. Its stand-occlusion range can be compensated separately because some of those LEDs shine into the monitor stand rather than onto the wall.

## Getting started

You need Windows, Python 3.10 or newer, and a USB upstream connection from the monitor to the computer.

```bat
python -m venv .venv
.venv\\Scripts\\activate
python -m pip install -r requirements-dev.txt
python -m evnia_ambiglow
```

For desktop-reactive modes, install the optional capture stack:

```bat
python -m pip install numpy dxcam
```

Without a capture provider, the app still works in **Off** and **Static** modes and reports why live modes are unavailable instead of silently pretending to run.

## Profiles

The desktop app lets you add a profile by executable name, optionally restrict it by window-title text, choose a mode, and start or stop the runtime. Settings are stored in the user profile, not in the repository.

A profile match is evaluated by:

1. enabled state,
2. executable match,
3. optional window-title match,
4. rule priority,
5. insertion order as the final tie-breaker.

The core engine does not require a specific media player or color-temperature application. Screen capture and color correction are providers behind small interfaces, so other Windows capture or color-management backends can be added without rewriting the profile engine.

## Architecture

```text
active window
     |
     v
profile/rule engine  ---> selected lighting mode
                              |
              +---------------+---------------+
              |                               |
        static/off                       live capture
              |                               |
              +---------------+---------------+
                              v
                 44-zone frame sampler
                              |
                 brightness / gamma /
                 black-floor / smoothing
                              |
                              v
                    132-byte RGB payload
                              |
                              v
                    WinUSB five-chunk writer
                              |
                              v
                    Philips Evnia 49M2C8900
```

The repository is deliberately split into small pieces:

- `evnia_ambiglow/core.py` – modes, profiles, priority rules, migration, and the verified five-chunk payload layout.
- `evnia_ambiglow/pipeline.py` – physical 44-zone sampling and RGB processing.
- `evnia_ambiglow/runtime.py` – background controller shared by the GUI and headless callers.
- `evnia_ambiglow/transport.py` – WinUSB enumeration, device opening, control transfers, and cleanup.
- `evnia_ambiglow/adapters.py` – foreground-window detection and optional desktop capture.
- `evnia_ambiglow/color.py` – provider boundary for Windows color correction and fallback providers.
- `evnia_ambiglow/__main__.py` – the Tkinter desktop interface.

## Live Studio development reload

The recovered Live Studio (`ambilight.py`) is at <http://127.0.0.1:8765/>. It is separate from the Tkinter launcher above. To test Python changes against Live Studio, open one terminal in this repository and run:

```powershell
.\.venv\Scripts\python.exe scripts\dev_reload.py
```

The watcher does not restart on startup. On Python edits at the repo root or in `evnia_ambiglow/`, it waits for 1.5 seconds of quiet, checks syntax, then invokes `scripts/restart_ambilight.ps1`. It ignores runtime config, tests and research. Refresh the browser for `studio.html` changes; the server reads it from disk without a daemon restart. `Ctrl+C` stops watching, not Live Studio. Add `--dry-run` to see reload decisions without touching the driver.

This is a development-only process restart, not an in-process hot swap. Keep only one watcher running. Restart briefly interrupts lighting; syntax checking does not guarantee the new build will start, and there is no automatic rollback or readiness check. Do not run alongside another restart/deploy job.

## Tests

The project uses the Python standard-library test runner:

```bat
python -m unittest discover -s tests -v
python -m compileall -q evnia_ambiglow tests
```

The tests cover profile matching and priority, configuration migration, physical LED mapping, BGRA-to-RGB conversion, payload size and chunking, runtime behavior, capture fallback, and native WinUSB seams.

## Limitations

The WinUSB path is implemented for this monitor, but the application cannot be tested against every hardware revision without the physical device attached. Desktop capture depends on Windows graphics support and the optional `dxcam` package. Color correction is provider-based: the app can fall back cleanly when a provider is unavailable, but no third-party color-temperature application is required by the core engine.

This is not a monitor firmware replacement. It talks to the exposed USB interface and leaves the monitor's own firmware in control of the LEDs.

## License

This project is licensed under **GNU GPLv3 or any later version**. See [LICENSE](LICENSE).

You may use, study, modify, port, and redistribute it, including adaptations for other monitors. If you distribute a modified version, the GPL requires you to provide the corresponding source code under the same freedoms.

If your modification works with another monitor, improves the capture pipeline, or fixes hardware behavior, please send it back to this repository as a pull request. That is the project's upstream contribution rule: improvements should not disappear into private forks.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).