# Evidence ledger

## Verified

- The project Tkinter window launches as `Evnia Ambiglow`.
- The unit suite passes: 25 tests OK at the last smoke run.
- `git diff --check` passed at the last smoke run.
- Philips Precision Center and its `EvniaServe.exe` backend have produced real vendor writes for the monitor.
- The vendor listener was observed at `http://localhost:10010/EvniaHub`.

## Derived

- The vendor backend is the lowest-risk first integration boundary.
- The own app's direct WinUSB failure is a boundary/integration failure, not evidence that the profile or capture engine is broken.

## Unverified / data gaps

- Own app through vendor backend: `NULL (Data Gap)`.
- Own app direct WinUSB physical write: `NULL (Data Gap)`.
- All 44 physical zones through own app: `NULL (Data Gap)`.
- Direct/Video live stream through own app: `NULL (Data Gap)`.
- Reconnect and restart persistence: `NULL (Data Gap)`.

## Evidence rule

Every future claim must name its path: `vendor_ui`, `vendor_hub`, `own_app_vendor_hub`, `own_app_direct_winusb`, or `synthetic_test`.
