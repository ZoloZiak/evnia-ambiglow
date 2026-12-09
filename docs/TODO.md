# Durable TODO

**Status (4 Dec):** Phase 0 active. The original working app was recovered; the Tkinter rewrite never reached hardware. See `docs/AUDIT-2026-12-04.md`. The 30 Nov VendorHub plan is superseded.

## Phase 0 – get back to the last known-good state

- [x] Recover `ambilight.py` / `studio.html` / `config.json` byte-exact (now at repo root; snapshot in `research/recovered/`).
- [x] Commit the recovered originals to git (branch `restore/original-ambilight`).
- [ ] Decide device owner: quit Precision Center / stop `EvniaServe.exe` (remove from autostart) while Ambilight runs.
- [ ] Connect the notebook to the Evnia (USB upstream); confirm `USB\VID_0CF2&PID_B201` is present.
- [ ] Run the original, open `http://127.0.0.1:8765`, test all 44 LEDs via `/api/test_led`.
- [ ] Test VLC live mode end-to-end.
- [x] Hidden autostart: HKCU Run `EvniaAmbilight` -> `wscript.exe //B //NoLogo scripts\ambilight_hidden.vbs` (reboot test pending).

## Phase 1 – fix the known issue and merge

- [ ] Hot-plug: a process started before the Evnia was attached stays in `static`/fps 0 forever (stale DXGI outputs; `find_evnia_output_idx` never recovers). Workaround: `scripts/restart_ambilight.ps1`. Fix: re-create factory in a fresh way or self-restart when output appears.
- [ ] Monitor USB hub sometimes fails enumeration after USB-C attach (`VID_0000&PID_0002 Device Descriptor Request Failed`); fixed by `pnputil /remove-device` + `/scan-devices` via elevated relay.
- [ ] DRM video (Chrome hardware overlay / Widevine) captures as black – document workaround (Chrome hardware acceleration off) or accept.
- [ ] "Only part of the strip lights": verify 5-chunk write + direct mode init lights all 44 zones.
- [ ] Port useful parts of the Tkinter rewrite (rules engine, tests) onto the working core – merge, don't replace.

## Phase 2 – live modes

- [ ] Add Direct capture smoke test with bounded frame rate and latency.
- [ ] Add Video mode smoke test against a real window.
- [ ] Add dropped-frame/error counters and payload hashes.
- [ ] Keep a deterministic synthetic capture fixture for regression tests.

## Phase 3 – physical validation

- [ ] Validate all 44 zones and orientation.
- [ ] Validate reconnect after backend/device interruption.
- [ ] Validate restart persistence.
- [ ] Record evidence in `docs/EVIDENCE.md`.

## Phase 4 – improvements from data

- [ ] Compare vendor-hub and direct-winusb latency/error rates.
- [ ] Tune smoothing, gamma, black floor, brightness and centre-bar compensation from recorded metrics.
- [ ] Add per-profile overrides only after the baseline path is stable.

## Rules for the next agent

- Do not treat the vendor Precision Center UI as the own app.
- Do not replay raw USB traces.
- Do not claim hardware success from unit tests.
- Keep exactly one phase active.
- Before a mutating action, update `.task_journal.jsonl`; after it, record evidence or failure.
- `NULL (Data Gap)` is the correct value for missing physical or latency data.
