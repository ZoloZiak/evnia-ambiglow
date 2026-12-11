# Vendor reverse-engineering archive

This directory contains historical evidence from Philips Precision Center and EvniaServe. It is not the own app runtime. Do not replay raw traces blindly.

- `trace_ec.js` – Frida instrumentation
- `vendor-evidence-20261130.md` – notes and observed vendor writes
- `captures/ec_trace.jsonl` – raw trace
- `internal-nlog.txt` – vendor log capture
- `INVESTIGATION_STATUS.md` – historical status
- `.cache_asar/` remains at project root because it is the extracted vendor Electron package and is large; treat it as reference-only.
