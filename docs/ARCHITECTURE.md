# Architecture and boundaries

## Systems

### Own application

Python/Tkinter package under `evnia_ambiglow/`. It owns profiles, active-window matching, capture, modes and user-facing status.

### Known working vendor stack

Philips Precision Center is a Chromium/Electron application. It talks to `EvniaServe.exe`, which exposes the local `EvniaHub` listener at `http://localhost:10010/EvniaHub` and owns the working WinUSB path.

### Experimental direct stack

`EvniaWinUSBTransport` attempts to talk to WinUSB directly. It is not the default success path and has not passed physical validation. Current live smoke result: `WinUsb_Initialize failed`.

## Intended adapter boundary

```text
AmbiglowRuntime -> LightingBackend protocol
                         |-- VendorHubBackend (first functional path)
                         |-- DirectWinUSBBackend (experimental fallback)
                         |-- FakeBackend (tests)
```

The backend must expose:

- `open() -> Readiness`
- `send_static(rgb) -> Result`
- `send_frame(payload) -> Result`
- `close()`
- `diagnostics() -> redacted dict`

A mutating result is never considered successful without an acknowledgement or an independently readable state.

## Non-goals

- Do not embed or copy the vendor Electron renderer into the Python app.
- Do not use the vendor UI as proof that the own app works.
- Do not add direct protocol guesses without a fixture and a failing-then-passing test.
