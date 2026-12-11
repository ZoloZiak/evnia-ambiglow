# Evnia Ambiglow investigation status

Updated: 2026-11-30

## Objective
Recover the vendor's real LED initialization/write protocol, compare it with the Python transport, then fix and physically validate all 44 zones.

## Current phase
Phase 7 active: corrected x86 WinUSB setup packet decoded live; dry-run static vendor adapter and legacy five-chunk comparison verified. Independent review and any standalone USB/physical test remain gated.

## Baseline evidence

- Live vendor process: `EvniaServe.exe`, PID `12628`, `--urls http://*:10010`
- Live renderer: `Evnia Precision Center.exe`, PID `7112`, window `Precision Center`
- Local SignalR listener: `[::]:10010`, owner PID `12628`
- Repository: `C:/Users/Zolo_lenovo/projects/evnia-vlc-ambiglow`
- Branch: `main`, upstream `origin/main`
- Existing modified files before this phase: `evnia_ambiglow/transport.py`, `tests/test_transport_native.py`
- Existing untracked files: `internal-nlog.txt`, `trace_ec.js`
- Vendor service observed: `EvniaServe.exe`, PID `10264`, 32-bit (`ia32` in Frida)
- Precision Center observed: PID `5920` plus additional Electron instances
- Existing Frida trace successfully hooked in the service process:
  - `Ec_Init` at `0x65c11350`
  - `Ec_WriteRegs` at `0x65c11630`
  - `Ec_ReadRegs` at `0x65c11610`
- Existing trace has **zero real `Ec_WriteRegs` events**. This is not evidence that the vendor never writes; it means the correct UI/backend action has not yet been correlated.
- Standalone Frida spawn is rejected as a strategy: `EvniaServe.exe` exits immediately outside its vendor context.
- Frida 17.26.3 rejects the obsolete `--no-pause` option.
- Project README claims: VID `0x0CF2`, PID `0xB201`, 44 RGB zones, 132-byte RGB payload, WinUSB control transfers.
- Current Python transport contains guessed/direct protocol elements, including initialization write `0x23 -> 04` and request fields `0x40/0x80`; these remain unverified until vendor trace/static evidence confirms them.

## Evidence policy

- Do not claim a hardware fix until a vendor-originated write or independently verified native control transfer is captured and the physical full-strip result is confirmed.
- Do not replay unknown mutating native writes after a crash or ambiguous process result. Inspect trace and process state first.
- Keep vendor evidence separate from inferred/project behavior.

## Next actions

1. Audit native ABI and dry-run adapter independently; current critic endpoint returned HTTP 403 (billing), so a separate cold review is required.
2. Keep the vendor service untouched and avoid standalone USB replay until a real, read-only boundary probe and exclusive-handle handoff plan exist.
3. Capture an independently addressable live-frame vendor trace before trying to map `E300` 132-byte five-chunk writes to the four-region `E980` static writes.
4. Require visual confirmation across all zones and a reconnect/restart run before declaring a hardware fix.

## Verification level

- L1: repository/process baseline documented ✓
- L2: Frida x86 decoder + Python ABI syntax/tests ✓
- L3: vendor renderer/backend boundary request captured ✓
- L4: native vendor RGB write + commit sequence and setup packet decoded ✓
- L5: project replay, full physical LED strip, reconnect and restart persistence ✗

