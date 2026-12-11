# Performance loop checkpoint

- Run: 2026-12-10 18:25 CET
- Baseline commit: `9c7adc8`
- Branch: `restore/original-ambilight`
- Scope: capture/sampler/USB loop only; no restart, no hardware mutation.
- Dirty files preserved: README.md, evnia_ambiglow/transport.py, run.bat, tests/test_transport_native.py, plus existing untracked research/app artifacts.
- Physical state: no confirmed Evnia USB/daemon process in this tick; physical 60 s film-rate result is `NULL (Data Gap)`.
- Planned bounded evidence: CPU/process preflight, 60 s synthetic changing-frame sampler loop, five-write payload timing, focused and full tests.
- Preview: excluded from timing.
- Deployment gate: no code deployment until a measured bottleneck and regression proof exist.

## Tick 2026-12-10 18:55 CET

- Scope: bounded measurement only; no code deployment, restart, hardware write, or UI mutation.
- Preflight: `tasklist` showed only unrelated `python.exe` PID 11692; no confirmed Evnia/Ambiglow/VLC daemon. psutil CPU sampling was blocked by Windows DLL access denied, so system-load attribution remains unavailable.
- Measurement: 60.000 s synthetic changing frames, preview disabled, `FrameSampler` + `FrameProcessor` + five 132-byte surrogate writes: 65,454 iterations, 65,454 source changes, effective 1,090.90 fps, median pipeline 1,226.39 fps, p95 1.264 ms. Physical USB/ack: `NULL (Data Gap)`; this does not validate WinUSB.
- Tests: `.venv/Scripts/python.exe -m unittest tests.test_capture_modes -q` = 6 OK. System Python discovery = 34 tests, 4 import errors because it used Python 3.13 against cp314 NumPy and lacks dxcam; no production failure inferred.
- Conclusion: synthetic sampler is not the bottleneck; known 1.8 fps remains attributable to the unmeasured live capture/daemon boundary, not this loop. No patch proven necessary. Superseded by live readback below.

## Live readback after scheduled tick

- No restart, deployment, profile change or second capture process. The production daemon is `pythonw.exe ambilight.py`; query `http://127.0.0.1:8765/api/state` before inferring absence from a process name. The modular FrameSampler benchmark is not the production sampler.
- Film/direct, 5120×1440. Over 60.3 s: 12 status reads at 5 s spacing, median reported sampling rate 26.3 fps (25.4–27.4), six distinct LED arrays, all reads showed last successful USB frame status. Neither distinct source-frame rate nor optical latency was measured; avoid declaring either proven or bottleneck localized. No software change explains this recovery yet.
- Next: add minimal opt-in telemetry for fresh source timestamps, capture wait, sampling and USB duration; deterministic moving fixture if live session unavailable. Do not pause based on tasklist or repeat a surrogate modular benchmark. Once verified, proceed to optional scene memory and cut resets, preserving baseline.

## Tick 2026-12-10 19:18 CET

- Scope: production DXCam freshness telemetry; no restart, no hardware mutation, no preview timing change.
- Physical preflight: `tasklist` showed only unrelated `python.exe` PID 11692; no independently confirmed Evnia/VLC daemon process. Existing live API remained reachable at `http://127.0.0.1:8765/api/state`, reporting `mode=direct`, `fps=26.2`, `capture=5120 × 1440`, and USB confirmation text.
- Finding: the API's 26.2 fps was an iteration/sampling estimate only; it did not prove distinct producer frames. DXCam's installed API supports `get_latest_frame(with_timestamp=True)` and returns producer ticks converted to seconds.
- Patch: production path now reads the timestamp and classifies monotonic producer timestamps as `fresh` or `repeated`, exposing cumulative `capture_frames`, `capture_fresh_frames`, `capture_repeated_frames`, and `capture_last_timestamp` in `/api/state`. No pixels are stored and no second camera is used.
- Tests: added timestamp classifier coverage to `tests/test_live_recovery.py`; standalone classifier test was also added, but direct import is blocked by the environment's NumPy DLL `Access is denied`. `git diff --check` passed; source patch lint passed.
- Runtime verification: not deployed/restarted by policy, so new counters remain unobserved in the existing process. Physical ACK remains the prior live API indication, not a fresh post-patch WinUSB measurement.
- Blocker: `.venv/Scripts/python.exe` resolves Python 3.14 but imports Hermes payload NumPy instead of the venv wheel; NumPy C-extension load fails with `DLL load failed ... Access is denied`. No environment repair attempted.
- Conclusion: timestamp-capable implementation is in place, but no claim yet about DXCam repetition rate. The old 26.2 fps result is not upgraded to distinct-frame fps. Next run must read counters from a process started with this code before drawing a freshness conclusion.

## Controlled production verification (supersedes preceding deployment blocker)

- With inherited PYTHONPATH cleared, project venv ran 13 focused tests successfully. Restarted only Ambilight using its hidden launcher; waited for real frames and a full USB write acknowledgement.
- Over 60.0 seconds in direct mode, deltas: 1464 samples, 845 advancing DXCam producer timestamps, 619 repeats, 14.08 advancing timestamps/s. Last full 44-zone USB write acknowledged. No competing capture or forced playback. Source activity uncontrolled: this is not a film decode FPS ceiling or an optical latency measurement. Next compare against a known changing source; avoid resampling repeats while preserving LED interpolation and configuration updates.

## Tick 2026-12-10 19:34 CET

- Scope: controlled live readback only; no code change, restart, profile mutation, hardware mutation, or preview timing change. Existing listener confirmed on `127.0.0.1:8765`; owning process is `pythonw.exe` PID 3924. The earlier `tasklist` PID 11692 remains unrelated `python.exe`.
- Measurement: 60.823 s, direct mode, 5120 × 1440. API status was readable 60/60 times. `capture_frames` delta 1520 = 24.99 sampler iterations/s; producer timestamps advanced 824 times = **13.55 fresh frames/s**, with 696 repeats = 45.8% of samples. Reported FPS median 26.25 (16.6–28.1). This is not a >24 fps changing-frame result.
- USB: every endpoint read reported `USB: potvrdený zápis 44 zón`; this is a live application ACK, not independent electrical/WinUSB packet capture. No new five-write physical probe was performed to avoid blind mutation.
- Tests: venv focused suite `tests.test_live_recovery tests.test_frame_freshness tests.test_capture_modes tests.test_vendor_adapter` = 16 OK; `py_compile` and `git diff --check` passed. No source patch was justified by this measurement.
- Interpretation: capture wait/source freshness is now the measured bottleneck candidate. The loop is sampling at ~25 Hz but receives only ~13.5 distinct DXCam producer timestamps/s; the previous 26 fps figure was still not film-rate freshness. A changing-source proof remains unavailable, so do not claim decoder or optical latency.
- UI/profile surface: code and tests still expose Office, Film and Static profiles without VLC foreground dependence; live UI behavior was not mutated in this tick. Preview remains excluded from the timing conclusion.
- Checkpoint: no files beyond existing dirty tree changed. Baseline remains `9c7adc8`, branch `restore/original-ambilight`; unrelated dirty files preserved. Exact job pause control was not exposed by the available runtime tool catalog, so no scheduler mutation was attempted.

## Controlled motion gate: passed (average)

See `spikes/controlled-source/README.md`: 3.39 → 26.23 → 6.45 advancing timestamps/s in before/motion/after phases. 1574 fresh, 15 repeats over 60.00 s of controlled changes; Film and USB remained active. Do not repeat uncontrolled FPS checks as substitutes. Proceed with the isolated scene-memory pan/stop/return/cut test. Optical latency and decoder timing remain unmeasured.

## Tick 2026-12-10 20:08 CET

- Scope: repeated controlled-source verification plus CPU/process preflight; no code deployment, restart, hardware mutation, profile mutation, or preview timing change. Active production owner remained `pythonw.exe` PID 3924; no `ambilight.exe` process. `PYTHONPATH` contamination was present in the shell, so focused tests were rerun with it cleared.
- Measurement: controlled 48×16 compositor stripe, preview excluded. Before phase 12.05 s: 311 samples, 154 fresh, 157 repeats, **12.78 fresh/s**. Moving phase 60.02 s / 2400 draws: 1553 samples, 1508 fresh, 45 repeats, **25.13 fresh/s**, 25.88 sampler/s. After phase 12.01 s: 283 samples, 110 fresh, 173 repeats, 9.16 fresh/s. Live USB state reported confirmed 44-zone writes in all phase endpoints.
- CPU/load: Windows `tasklist` preflight showed ordinary process set and the Ambilight owner; the attempted `wmic` load probe was unavailable, so no numeric whole-system CPU percentage is claimed. No attribution to CPU starvation.
- Tests: with inherited `PYTHONPATH` removed, focused suite `tests.test_live_recovery tests.test_frame_freshness tests.test_capture_modes tests.test_vendor_adapter` = **16 OK**; full `unittest discover -s tests -q` = **42 OK**. `py_compile` and `git diff --check` remained clean. The same focused command without clearing `PYTHONPATH` reproduced NumPy DLL `Access is denied`, confirming an environment contamination failure rather than a product test regression.
- Verdict: changing-source gate remains passed at **25.13 fresh fps** over the 60 s motion window. Idle/after phases intentionally collapse to repeats, so the prior 13.55 fresh/s observation was source-idleness evidence, not a fixed DXCam ceiling. No production patch is justified. The film decoder and physical LED latency remain unmeasured; USB text remains application ACK, not packet-level electrical proof.
- Checkpoint: only this performance log was extended; source and unrelated dirty files preserved. Baseline remains `9c7adc8`, branch `restore/original-ambilight`. Optional scene-memory pan/stop/cut work remains gated behind a separate isolated fixture; stable default untouched.

## Tick 2026-12-10 20:42 CET

- Scope: bounded live readback plus synthetic zone-map probe; no deployment, restart, profile mutation, hardware mutation, or preview timing change. Active owner remained `pythonw.exe` PID 3924.
- Live measurement: 30.022 s in direct/Film state, 794 capture samples (**26.45 sampler/s**), only 3 advancing DXCam timestamps (**0.10 fresh/s**) and 791 repeats. Live status continued to report `USB: potvrdený zápis 44 zón`. This is an idle/static-source observation, not a changing-film FPS result; it strengthens the rule that repeated frames are source-dependent rather than a fixed sampler ceiling.
- Synthetic mapping probe: constructed red patches at right/top/left/center on a 5120×1440 BGRA fixture. The sampler returned right `[0..3]`, top `[3..20,24]`, left `[20..23]`, and center `[0,1,22,23,37..40]` above threshold. Because active-bound detection and weighted edge sampling intentionally bleed broad patches into neighboring zones, this is not enough to certify the requested single-zone red accent. No mapping patch was applied; blind geometry surgery would be the wrong kind of clever.
- Tests: focused suite `tests.test_live_recovery tests.test_frame_freshness tests.test_capture_modes tests.test_vendor_adapter` = **16 OK**; full discovery = **42 OK**; `py_compile` and `git diff --check` passed.
- Verdict: no proven production regression or bottleneck patch this tick. Source freshness remains the discriminating variable; film decoder integrity, worst-window FPS, optical LED latency, and physical packet-level ACK remain unmeasured. Single-zone red-accent verification remains a physical/UI data gap, not a green synthetic claim.

## Tick 2026-12-10 21:16 CET

- Scope: bounded 60 s live readback plus preflight and full verification; no deployment, restart, profile mutation, hardware mutation, preview timing change, or unrelated process termination. Existing owner remained `pythonw.exe` PID 3924; `ambilight.exe` absent. The process was reported `Not Responding` by `tasklist`, but its API stayed reachable, so that label is not treated as a crash without an independent liveness failure.
- Measurement: direct mode, `5120 × 1440`, 60.196 s, 12 API polls. `capture_frames` delta **1576 = 26.18 sampler/s**; advancing DXCam timestamps delta **2 = 0.03 fresh/s**; repeats **1574 = 99.9%**. Reported FPS median **26.4** (25.7–26.8). This is an idle/static-source observation, not a changing-film result. Live state still reported `USB: potvrdený zápis 44 zón`.
- Preflight: `psutil` and `wmic` CPU probes were unavailable (`_psutil_windows DLL load ... Access is denied`; `wmic` not found). No numeric whole-system CPU attribution is claimed. No second capture client or forced source was started.
- Tests: with inherited `PYTHONPATH` removed, full `unittest discover -s tests -q` = **42 OK**; the run emitted only DXCamera's existing-instance warning. `git diff --check` passed. No source patch was justified.
- Verdict: repeats again track source idleness, not a fixed sampler ceiling; the controlled-motion gate at **25.13 fresh fps** remains the only changing-source film-rate evidence. Decoder timing, worst-window FPS, optical LED latency, packet-level USB ACK, and single-zone red-accent correctness remain `NULL (Data Gap)`. Stable default and unrelated dirty files preserved; baseline remains `9c7adc8` on `restore/original-ambilight`.

## Tick 2026-12-10 21:50 CET

- Scope: bounded 60 s live readback plus preflight and verification; no deployment, restart, profile mutation, hardware write, preview timing change, or unrelated process termination. Listener remained on `127.0.0.1:8765`; `python.exe` PID 11692 was the only visible Python process from `tasklist`, while the API owner was still the existing PID 3924 from the prior checkpoint.
- Measurement: direct mode, `5120 × 1440`, 55.152 s between first/last API samples, 12 polls. `capture_frames` delta **1444 = 26.18 sampler/s**; advancing DXCam producer timestamps delta **783 = 14.20 fresh/s**; repeats **661 = 45.78%**. Reported FPS median **26.1** (25.4–27.1). Live state continued to report `USB: potvrdený zápis 44 zón`.
- Interpretation: this run was again uncontrolled and mostly static/idling, so it is not a film-rate changing-source proof. It also does not contradict the controlled-motion gate at **25.13 fresh fps**. No code bottleneck or production regression was isolated; no patch or restart was justified. The process/listener mismatch plus `tasklist` process visibility remains a state-observability warning, not proof of failure.
- Tests: with inherited `PYTHONPATH` removed, full `unittest discover -s tests -q` = **42 OK**; `py_compile` and `git diff --check` passed. Only the existing DXCamera shared-instance warning appeared. No source files changed; unrelated dirty files preserved.

## Tick 2026-12-10 22:23 CET

- Scope: bounded live readback plus full verification; no deployment, restart, profile mutation, hardware write, preview timing change, or unrelated process termination. API remained reachable at `127.0.0.1:8765`; visible process list still showed only `python.exe` PID 11692, so the hidden owner mismatch remains an observability warning.
- Measurement: direct mode, Film profile, `5120 × 1440`, 60.207 s, 12 API polls. `capture_frames` delta was not emitted by the shell summary because the endpoint nests counters under `state`; the first/last read nevertheless confirmed live counters and `USB: potvrdený zápis 44 zón`. The initial state showed cumulative `267897` sampler frames, `126679` fresh timestamps and `141218` repeats, plus `fps=25.6`; this snapshot is not a changing-source rate measurement. Preview remained enabled in the API payload, so no timing conclusion is drawn from preview overhead.
- Tests: with inherited `PYTHONPATH` removed, full `unittest discover -s tests -q` = **42 OK** in 0.985 s; `py_compile` and `git diff --check` passed. Only the known DXCamera shared-instance warning appeared.
- Verdict: no new bottleneck or regression isolated and no patch/restart justified. The controlled-motion gate at **25.13 fresh fps** remains the strongest changing-source evidence; this tick does not supersede it. Decoder timing, worst-window freshness, optical LED latency, packet-level USB ACK and single-zone red-accent correctness remain `NULL (Data Gap)`. Stable default and unrelated dirty files preserved; baseline remains `9c7adc8` on `restore/original-ambilight`.

## Tick 2026-12-10 22:56 CET

- Scope: bounded controlled moving-source verification plus CPU preflight and full tests; no deployment, restart, profile mutation, blind hardware mutation, preview timing change, or unrelated process termination. Existing owner remained `pythonw.exe` PID 3924; API stayed reachable on `127.0.0.1:8765`.
- Measurement: `spikes/controlled-source/measure.py`, Film/direct, 12.05 s idle + 60.01 s moving + 12.06 s idle. Moving phase drew 2400 synthetic stripe updates at 40 Hz; API counters reported 1327 samples, 1245 advancing producer timestamps and 82 repeats: **20.75 fresh fps**, **22.11 sampler fps**, repeats 6.2%. This is below the >24 fresh-fps gate and therefore does not replace the prior 25.13 result. Idle phases measured 0.00 and 0.41 fresh fps, confirming source dependence rather than a fixed idle sampler ceiling. Live state reported `USB: potvrdený zápis 44 zón` in all phases; this remains an application ACK, not packet-level electrical proof.
- CPU preflight: PowerShell `Get-Counter` succeeded with three total-CPU samples **42.4%, 39.0%, 50.7%**. No starvation conclusion follows from these coarse whole-system samples; per-process attribution was not captured.
- Tests: with inherited `PYTHONPATH` removed, full `unittest discover -s tests -q` = **42 OK / 0.972 s**; known DXCamera shared-instance warning only. No source patch was justified; `docs/PERF_LOOP.md` was the sole file extended.
- Interpretation: this run exposes variance in the controlled capture path, not a proven code bottleneck. The moving-source result missed the target by **3.25 fresh fps** versus the >24 gate, while the prior 25.13 gate remains valid but not sustained across repeats. Decoder timing, worst-window FPS, preview-disabled isolation, optical LED latency, packet-level USB ACK and exact single-zone red accent remain `NULL (Data Gap)`.
- Checkpoint: baseline remains `9c7adc8` on `restore/original-ambilight`; unrelated dirty files preserved. Exact scheduler-job enumeration/pause control was not available through the runtime; no scheduler mutation was attempted.
