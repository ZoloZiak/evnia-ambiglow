# Durable TODO — Evnia Ambiglow

**Status (10 Dec, rewritten):** Phase 0 recovery is done. Baseline commit
`9c7adc8` on branch `restore/original-ambilight`, **2 commits unpushed**,
working tree dirty. The cron perf-loop (9 ticks, 18:25–22:56) measured
sampler freshness in a circle and never touched the feature the user
actually asked for: background-as-extension, not background-as-stretch.
This file is now the single source of truth — update it every tick,
checkboxes only flip after evidence, not after "should work now".

## Phase -1 — Housekeeping (blocks everything else, do first)

- [ ] `git add -A && git commit` the current dirty tree (telemetry patch +
      research/spike docs) with a real message, not a vague one.
- [ ] `git push origin restore/original-ambilight` — clears the 2 unpushed
      commits (`9c7adc8`, `57c57c7`). Never let this branch sit ahead of
      origin across a context handoff again.
- [ ] Decide `main` vs `restore/original-ambilight`: either merge or document
      why the recovery branch stays separate. `AGENT_HANDOFF.md` must say
      which branch is truth.

## Phase 0 — get back to the last known-good state (carried over, mostly done)

- [x] Recover `ambilight.py` / `studio.html` / `config.json` byte-exact (now at repo root; snapshot in `research/recovered/`).
- [x] Commit the recovered originals to git (branch `restore/original-ambilight`).
- [x] Hidden autostart: HKCU Run `EvniaAmbilight` -> `wscript.exe //B //NoLogo scripts\ambilight_hidden.vbs`.
- [x] Device owner conflict with Precision Center/EvniaServe resolved enough for live runs (see Phase 1 for the recurring re-occupation bug).
- [x] USB upstream confirmed; `/api/test_led` exercised during zone-mapping work (verify 18/44 zones note is still current, not stale).
- [x] VLC live mode tested end-to-end multiple times (10 Dec ticks).

## Measured facts — 12 Dec session (read before re-diagnosing anything)

Four hypotheses were raised and **all four were killed by measurement**. Do not
re-propose them without new evidence:

1. **DRM/Widevine black capture** — dead. Capture returns real content during
   playback (`col_max` min 163, no black columns at all).
2. **R/B channel swap** — dead. Sent pure red, green, blue down the whole strip;
   user physically saw red, green, blue in that order. Channels are correct.
3. **Pillarbox misdetection** (16:9 on 32:9) — dead. Analysed six live preview
   snapshots numerically with the production `detect_active_x_bounds` logic at
   thresholds 14/35/60: every snapshot yields 100 % width via the `detect` path,
   not the fallback. `active_bounds=[0,5120]` is CORRECT, not a failure.
4. **GPU overlay compositing** — dead as a *fix*. A/B with Chrome flags during
   fullscreen video: default 3.56 fresh/s, `--disable-gpu-compositing`
   3.28 fresh/s, `--disable-gpu` 0.56 fresh/s. Disabling composition does not
   help and `--disable-gpu` makes it worse.

### The real symptom, measured independently of the daemon

`spikes/dxgi_rate_probe.py` (counts timestamp advances AND actual pixel changes,
so a classification bug is distinguishable from a true stall), run while a
fullscreen video played:

| metric | fullscreen video | idle desktop |
|---|---|---|
| polls | 21.3/s | 1.8/s |
| timestamp advances | 6.2/s | 1.8/s |
| **real pixel changes** | **0.2/s** | 1.6/s |

Four pixel changes in twenty seconds of playing video. The frames arrive and are
genuinely static, so this is NOT the daemon mis-counting freshness.

`spikes/winrt_capture_probe.py` (WinRT Graphics Capture via `windows-capture`,
which should include overlay planes) measured 0.5 pixel changes/s — **also
blind**. But it also reported only 1.6 frames/s where WinRT should deliver ~60,
which means the synthetic test harness (muted YouTube iframe with
`--autoplay-policy=no-user-gesture-required`) probably never actually played.

- [ ] **BLOCKED / NEXT: prove the test harness plays video before trusting any
      capture-API conclusion.** Both capture APIs reporting "blind" with
      implausibly low frame counts points at the harness, not at Windows. Verify
      by capturing one frame to PNG and *looking* at it while content plays.
      Only after the harness is proven should WinRT-vs-DXGI be judged.
      Do NOT rewrite the capture layer before this is settled.

### Colour: the blue cast is explained and fixed

The user runs f.lux at 1200 K, but f.lux filters *after* the DXGI layer, so
capture sees a raw cold screen. The daemon's own f.lux read is broken and
reports `flux_white=[6500]` against a real 1200 K. With `kelvin=3000` the blue
multiplier is only 0.431, too weak for such a cold source, so B dominated R
(measured R=496 G=347 **B=512**, dom=B, frozen for tens of seconds).
Setting `kelvin=1800, saturation=1.6` dropped B from 512 to 61 (8x) and flipped
dominance back to R. Live via `POST /api/config`, no restart.

## Done without the panel (monitor unplugged)

Checkboxes here flipped only after a read-back, not after the edit:

- [x] HKCU Run `EvniaStudio` reads back as
      `wscript //B //NoLogo scripts\studio_hidden.vbs`. `EvniaAmbilight` was
      already present and was left alone.
- [x] `find_evnia_output_idx` retries after a DXGI exception instead of
      aborting both attempts. `python -m unittest tests.test_live_recovery`
      → 5/5 OK. The venv has no pytest module, so this was unittest, not a
      claimed pytest run.
- [x] A missing panel no longer sits in `static` forever. Config persisted as
      `profile=office`, `mode=live`, kelvin left at 1800. After kill +
      `scripts\ambilight_hidden.vbs`, `GET /api/state` returned
      `mode=waiting`, `health=waiting_for_output`,
      `capture=Čakám na výstup Evnie 5120 × 1440`. Studio launcher brought up
      exactly one `studio_app.py`.
- [ ] Plugging the panel back in and seeing the wall follow: **NULL (Data Gap)**.
      The wait loop is what should pick the 5120×1440 output up. Nobody watched
      that transition.



## Phase 1 — Unresolved user-reported bugs (10 Dec, still open)

- [ ] **Mode switching broken outside VLC.** User (10 Dec): "stále nemám
      funkčnú appku kde si môžem prepínať módy... teraz to nejde vôbec lebo
      to nie je vlc". `profiles.py` only exposes office/film/static as data —
      nothing currently drives a mode switch from "VLC is foreground" or any
      other app signal. Fix: a foreground-app watcher (not VLC-specific —
      user explicitly rejected VLC-only detection) that maps
      process-name → profile, configurable, with a manual override that always
      wins.
- [ ] **Oversmoothing complaint.** User: "mám pocit že moc vyhladzuješ".
      `profiles.py` film profile has `smooth_alpha=0.75, attack_alpha=0.97` —
      re-derive these from the controlled-source measurements, don't guess.
- [ ] **EvniaServe/Precision Center re-occupies the USB device** intermittently,
      killing the app's write access. Need a startup check + clear error state
      in `/api/state`, not silent 0 fps.
- [ ] **Hot-plug / boot race — confirmed root cause of "after Windows start it
      never works" (12 Dec).** The HKCU Run entry `EvniaAmbilight` IS present
      and correct, and the vendor app has NO autostart entry anywhere
      (checked HKLM Run, both Startup folders, scheduled tasks, services) —
      so the vendor is not what kills the boot run. The process started at
      logon can stay in `static`/fps 0 forever (stale DXGI outputs;
      `find_evnia_output_idx` never recovers), and on 12 Dec it was found
      alive as PID 14260 with a DEAD `/api/state` — a silent zombie.
      Workaround used: kill + `wscript //B scripts\ambilight_hidden.vbs`
      (recovered to direct mode, 15.8 fps, 44-zone ACK).
      Real fix: a supervisor loop inside the daemon — if no Evnia DXGI output
      or `/api/state` unresponsive for N seconds, re-create the capture
      factory, and self-restart as a last resort. Must also expose a
      `health` field so a zombie is visible instead of silent.
- [ ] Monitor USB hub sometimes fails enumeration after USB-C attach
      (`VID_0000&PID_0002 Device Descriptor Request Failed`); workaround via
      `pnputil /remove-device` + `/scan-devices` through the elevated relay.
- [ ] DRM video (Chrome hardware overlay / Widevine) captures as black —
      document the workaround (disable Chrome hardware acceleration) or
      accept as a known limitation.
- [ ] Port useful parts of the earlier Tkinter rewrite (rules engine, tests)
      onto the working core — merge, don't replace the working original.

## Phase 2 — Background extension, not stretch (the actual open ask)

**Definition (user's spec, verbatim intent):** LEDs must render an
*extension* of the image — a virtual canvas larger than the screen, where
colours already seen are kept in place and shifted by estimated background
motion — not a stretch/interpolation of the edge pixel band. Read not just
the in-frame edge strip (`edge_sampler.py` current behaviour, 24 of 44
zones) but a band just past the visible edge too, with weight decaying by
distance. On a hard cut, discard the old scene instantly — no bleed-through.

Current code reality: `edge_sampler.py` has **zero** motion/memory concept.
It is a pure per-frame edge-colour extractor (18 top + 3 left + 3 right,
weighted mean with a chroma-accent override). `profiles.py` only tunes decay
alpha, not spatial extrapolation. Grepping the whole repo for
`scene_memory`/`virtual canvas` returns 0 code hits — only 4 doc mentions in
`PERF_LOOP.md` that said "next" and never happened.

### 2.1 — Decisive experiment first (cheapest, run before writing any engine)
- [ ] Shot: camera pans a lamp out past the right frame edge, holds, pans
      back, then a hard cut. Watch the right-wall LEDs through that sequence
      on the *current* (stretch-only) pipeline.
  - (a) wall waits, then jumps stably when lamp returns → build a parallel
        low-res decoder + measured time-advance (go to 2.2).
  - (b) wall starts early and slowly catches up → a second decoder is
        redundant versus a cheap directional filter; do NOT build 2.2.
  - (c) the gap varies on repeats of the same transition → a fixed advance
        won't work; measure capture/compute/write jitter first, before any
        of 2.2/2.3.
  - This test must NOT be run on "lamp already past the edge, staying put" —
    that's the inverse case (object truly gone) and is out of scope here.

### 2.2 — Virtual canvas + motion estimate (only if 2.1 says "a")
- [ ] New isolated module `spikes/scene-memory/` (NOT touching
      `edge_sampler.py` directly yet) — virtual canvas = screen size + N%
      margin per side.
- [ ] Cheap motion estimate: no full optical flow needed first pass — try
      block-matching the outer edge band only (correlate last-frame edge
      strip against this-frame edge strip, horizontal shift only). Escalate
      to real optical flow only if block-match proves too noisy.
- [ ] Shift the stored margin content by the estimated motion vector each
      frame; decay unseen-for-N-frames content toward neutral.
- [ ] Cut detection: large global frame delta (histogram or mean-abs-diff
      above threshold) → flush the whole virtual canvas instantly, skip the
      decay ramp.
- [ ] Unit tests with synthetic pan/hold/cut sequences (same style as
      `spikes/controlled-source/measure.py`) before any live wiring.

### 2.3 — Wire into production (only after 2.2 passes its own synthetic gate)
- [ ] Feature-flagged in `config.json` (`scene_memory: false` default) —
      stable current behaviour stays the default until physically validated.
- [ ] Physical validation: repeat the 2.1 lamp shot live, confirm the wall now
      holds position through the pan and flushes cleanly on the cut.
- [ ] Record result in `docs/EVIDENCE.md`, not just PERF_LOOP prose.

## Phase 3 — Close the perf-loop measurement question (don't reopen it)

The controlled-motion gate (>24 fresh fps) passed once at 25.13 fps
(`spikes/controlled-source/README.md`) and missed once at 20.75 fps. This
variance is unexplained but is **not allowed to block Phase 2** unless 2.1's
jitter case (c) triggers — in that case, come back here first:
- [ ] One more controlled run with CPU-load logging per sample (not just
      three coarse `Get-Counter` snapshots) to see if the 20.75 vs 25.13 gap
      correlates with system load.
- [ ] If inconclusive after this single run, declare "variance accepted,
      not a blocker" and stop measuring FPS in a circle.
- [ ] Validate all 44 zones and orientation physically (carried over from the
      old Phase 3 — still not closed out with recorded evidence).
- [ ] Validate reconnect after backend/device interruption.
- [ ] Validate restart persistence.

## Phase 4 — Universalization (user's explicit long-term ask)

> "musí to byť univerzálnejšie nie web stránka ale appka, kde si vyberáš
> program pri ktorom má byť aký režim... vlc je len jeden príklad."

- [ ] Config-driven process→profile map, editable without code changes.
- [ ] f.lux-aware colour temperature read (user wants *live* temperature
      pulled from f.lux, not computed — f.lux filters after the DXGI layer,
      so `GetDeviceGammaRamp` reads raw cold values; must hook f.lux's own
      state, not the display driver).
- [ ] Compare vendor-hub and direct-WinUSB latency/error rates.
- [ ] Tune smoothing, gamma, black floor, brightness and centre-bar
      compensation from recorded metrics, not guesses — see Phase 1
      oversmoothing complaint for the first concrete case.
- [ ] Package for GitHub release with GPLv3 + "improvements must come back
      as a PR" clause (already decided — confirm it's actually committed in
      `LICENSE`/`README.md`, not just agreed in chat).

## Developer feedback loop — Live Studio

- [x] Opt-in debounced Python watcher invoking the existing hidden restart path; see `scripts/dev_reload.py` and README. Syntax failures skip the restart. This does not alter capture, smoothing or USB timing.
- [x] Controlled live restart: watcher stopped PID 3924 and launched PID 14260. From the save signal, the new API responded at 11.03 s and first observed 44-zone app ACK at 11.48 s (Office/Direct). This measures deployment, not optical delay.
- [ ] Verify restart preserves the effective profile: the controlled test resumed in Office, not Film as seen in an earlier live check; verify the profile immediately before and after in the same run before diagnosing persistence.
- [ ] Separately measure screen-to-wall delay with a visible **on → off** transition, not the lamp moving outside the frame. Only revisit decoder lookahead if a repeatable fixed delay remains after separating it from smoothing.

## Rules for the next agent / next tick (carried over, still true)

- Do not treat the vendor Precision Center UI as the own app.
- Do not replay raw USB traces.
- Do not claim hardware success from unit tests.
- Keep exactly one phase active at a time; this file is the checklist, not
  `PERF_LOOP.md` prose — if a perf tick produces a decision, write the
  checkbox here, not just a paragraph there.
- Before a mutating action, update `.task_journal.jsonl`; after it, record
  evidence or failure.
- `NULL (Data Gap)` is the correct value for missing physical or latency
  data — do not round it up to "probably fine".
- Commit and push at the end of every session that changes code — a plan
  the user already had to repeat twice (4 Dec) does not get a third ask.
