# Evnia Ambiglow – handoff

This file is the first read after reopening the project. **Read `docs/AUDIT-2026-12-04.md` first.**

## Truth in one paragraph

A working app existed 15–29 Nov: `ambilight.py` + `studio.html` (Live Web Studio on `http://127.0.0.1:8765`) + `config.json`, autostarted via HKCU Run `EvniaAmbilight`. On 29 Nov it was killed (autostart removed) and then deleted by a rewrite subagent; the committed Tkinter app (`42077fa`..`f3216ee`) never worked (stub transport, wrong GUID, no FILE_FLAG_OVERLAPPED). The original was recovered byte-exact into `research/recovered/` on 4 Dec. The direct WinUSB path is correct; the device must be owned by exactly one process, so Philips Precision Center / `EvniaServe.exe` must not hold it while Ambilight runs.

## Read in this order

1. `docs/AUDIT-2026-12-04.md` – what happened and why
2. `docs/TODO.md` – active roadmap
3. `ambilight.py`, `studio.html` (repo root) – the recovered working original; `research/recovered/` holds v1 + config snapshot
4. `docs/EVIDENCE.md`, `docs/DATA_PLAN.md`
5. `research/vendor/` – 30 Nov reverse-engineering artefacts (mostly re-derived facts)
6. `.cache_asar/` – extracted vendor Electron package; reference only

## Do not make these mistakes again

- Never delete or "clean up" working code without first committing it.
- `vendor_ui` working does not mean `own_app` working. Every test report must name the path under test.
- A flashing window is not a reason to kill an unknown `pythonw.exe` – identify what it is first.
- The VendorHub/EvniaServe adapter plan from 30 Nov is **superseded**: direct WinUSB worked before.

## Current first task

Restore the recovered original as the runtime baseline (commit it first), ensure Precision Center/EvniaServe does not own the device, then verify all 44 LEDs physically via Studio `/api/test_led`. Requires the notebook to be connected to the Evnia (USB upstream) – on 4 Dec it was not.

## Current commands

```bat
rem from the repository root
.venv\Scripts\python.exe ambilight.py
rem then open http://127.0.0.1:8765

rem hidden autostart (HKCU Run "EvniaAmbilight"):
wscript.exe //B //NoLogo scripts\ambilight_hidden.vbs
```
