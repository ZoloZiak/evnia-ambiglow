# Improvement data plan

## Goal

Build a small, privacy-safe dataset that tells us whether a change improves the real product rather than merely making tests green.

## One record per run

```json
{
  "timestamp": "redacted-or-local",
  "path": "own_app_vendor_hub|own_app_direct_winusb|synthetic_test",
  "model": "49M2C8900",
  "mode": "static|direct|video|ambient|off",
  "backend_state": "ready|unavailable|unknown",
  "capture_provider": "none|dxcam|fixture",
  "frame_size": [0, 0],
  "payload_sha256": "redacted fixture hash",
  "frames": 0,
  "dropped_frames": 0,
  "write_latency_ms": null,
  "write_errors": 0,
  "zones_seen": 0,
  "reconnect_ok": null,
  "restart_persistence": null,
  "notes": ""
}
```

## Metrics

- readiness success rate;
- write latency p50/p95;
- dropped-frame rate;
- backend errors by reason;
- zone coverage and orientation;
- reconnect recovery time;
- restart persistence;
- subjective uniformity, recorded separately from machine metrics.

## Privacy

Do not store raw screenshots, credentials, bearer URLs, or unredacted window titles. Use synthetic frames for repeatable tests and store only hashes/metadata for real captures.

## Decision rule

No tuning change is accepted unless it improves a named metric without regressing zone coverage or error rate. Missing physical measurements remain `NULL (Data Gap)`, not guessed values.
