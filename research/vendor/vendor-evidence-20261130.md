# Vendor evidence: Ambiglow / EvniaServe

Captured: 2026-11-30

## Strong evidence

### Device identity

EvniaServe log reports the target monitor through both interfaces:

- USB device: VID `0x0CF2`, PID `0xB201`
- HID interface observed: `MI_01`
- Model: `49M2C8900`
- Firmware version reported: `03 32 07 10 09`
- DDC/CI support reported as true

### Vendor Ambiglow model

`Default.pcenter` contains a `ModuleAmbiglow` block with these VCP codes:

| Semantic field | VCP code | Stored value | Allowed values |
|---|---:|---:|---|
| Ambiglow light mode | `0xE2A019` | `1` | `0..7` |
| Ambiglow colors | `0xE2A01A` | `6` | `0..0x0D` |
| Ambiglow light position | `0xE2A01B` | `0` | `0, 2, 4` |
| Ambiglow brightness | `0xE2A01C` | `0` | `0..2` |
| Ambiglow speed | `0xE2A01D` | `0` | `0..2` |
| Ambiglow light direction | `0xE2A01E` | unavailable/error state | not recovered |

The same profile contains:

- `EffectEnable: false` inside `ModuleAmbiglow`
- top-level `ENEEffectEnable: true`
- `EffectInfo.EffectEnable: true`
- current effect: `FollowVideo`, value `1`
- effect list values:
  - `FollowVideo = 1`
  - `FollowAudio = 2`
  - `ColorShift = 3`
  - `ColorWave = 4`
  - `Breathing = 5`
  - `StarryNight = 6`
  - `Static = 7`

This proves the vendor stack has two related state layers: monitor-side `ModuleAmbiglow` VCP state and a higher-level ENE effect engine. They must not be conflated.

### Vendor transport path

The vendor log reports:

- `CUSBENE6K7732.USBCableLivingSwitch`
- `CUSBENE6K7732.ParameterSet`
- `PHLDisplay.ParameterToDevice`
- `EffectTimerMgr` capture start/stop
- DDC/CI reads and writes through `DDCHelper`

A vendor operation logged `ParameterToDevice` after effect data handling. This is the best current lead for the live UI matrix.

The log also shows VCP command activity for Ambiglow state, including a read of `0xE2A01D`. Therefore the first controlled matrix should use the vendor's DDC/CI path and the exact VCP fields above before touching raw USB RGB writes.

## Live renderer boundary capture

With Precision Center running against `EvniaServe.exe` PID `12628` and listener `http://localhost:10010/EvniaHub`, the vendor log captured real `GetTaskAsync` requests from the Ambiglow page. The device type argument is `100000` for monitor `49M2C8900`.

Observed request sequence from the live session:

```text
Effect_Enable             [100000, false]
SyncEffect_EnableDevice   [100000, "[]"]
Effect_Enable             [100000, true]
Effect_Change             [100000, 7]   # Static
Effect_Change             [100000, 1]   # FollowVideo
Effect_BrightnessChange   [100000, 1]
Effect_BrightnessChange   [100000, 2]
Effect_BrightnessChange   [100000, 3]
```

Each request carried a real UUID `requestId` and was followed by vendor-side `ParameterSet` / `USBCableLivingSwitch` processing. This proves the renderer-to-backend boundary and the ENE effect argument order. It does not yet prove the native USB frame payload or physical full-strip application.

The `Light Sync` interaction also triggered cleanup/start sequencing rather than a single RGB frame call: effect capture was stopped, sync devices were cleared, and effect state was re-enabled. This is evidence that ENE effect lifecycle must precede any live frame replay.

## Trace result

The attach trace was successfully installed against the live `EvniaServe.exe` process and hooked:

- `Ec_Init`
- `Ec_ReadRegs`
- `Ec_WriteRegs`
- `Ec_Run`, `Ec_ResetAndStop`, `Ec_ReConnect`, `Ec_Exit`
- `winusb.dll!WinUsb_ControlTransfer`
- `hid.dll!HidD_SetFeature`
- `hid.dll!HidD_SetOutputReport`

A fresh harmless Ambiglow UI action produced the first real native write trace. The vendor sequence was:

```text
Ec_WriteRegs(0x0023, 1) = 04
Ec_WriteRegs(0xE021/31/41/51, 1) = 01
Ec_WriteRegs(0xE020/30/40/50, 1) = 00
Ec_WriteRegs(0xE022/32/42/52, 1) = 00
Ec_WriteRegs(0xE023/33/43/53, 1) = 00
Ec_WriteRegs(0xE029/39/49/59, 1) = 04
Ec_WriteRegs(0xE980, 3) = 6C 00 00
Ec_WriteRegs(0xE983, 3) = 6C 00 00
Ec_WriteRegs(0xE986, 3) = 6C 00 00
Ec_WriteRegs(0xE989, 3) = 6C 00 00
Ec_WriteRegs(0xE02F/3F/4F/5F, 1) = 01
```

This is the first vendor-originated RGB payload and commit sequence captured in this investigation. The previous project assumption `0x23 -> 04` was correct, but incomplete: each 3-byte color block is written at `E980 + 3*n` and each four-zone block has a trailing commit at `E02F + 0x10*n`.

The current trace decoder also recorded `WinUsb_ControlTransfer` return `0x1` for these writes, but its setup-packet decoder hit an x86 pointer read fault because the Frida argument interpretation for this call is not yet ABI-correct. Therefore transfer acceptance is not yet independently decoded at the WinUSB layer; the `Ec_WriteRegs` return and vendor call sequence are the stronger evidence.

## Follow-up: x86 WinUSB ABI decoded from a fresh vendor action

The x86 `stdcall` call passes `WINUSB_SETUP_PACKET` **by value** as two 32-bit stack words, not a pointer. `args[1]` supplies `bmRequestType`, `bRequest`, `wValue`; `args[2]` supplies `wIndex`, `wLength`; `args[3]` is the buffer pointer; `args[4]` the buffer length; `args[5]` the transferred-count pointer. The corrected Frida decoder caught 29 unique calls in a subsequent effect-off action (58 rows because two hooks were accidentally attached). Every decoded call had `bmRequestType=0x40`, `bRequest=0x80`, `wValue=0`, `wIndex=register`, and `wLength=bufferLength` (1 or 3); all 58 observed WinUSB returns were `0x1`. This supports the setup packet and return status only. The `Effect` UI action switched off and emitted `0x23=00`, so **do not conflate this new trace with the earlier 29-write static-on trace (`0x23=04`)**.

The project's previous Python packet reversed `wValue` and `wIndex` and first attempted a pointer-shaped native call. The former addresses the wrong EC register; the latter risks a native crash. `transport.py` now uses a by-value `_WINUSB_SETUP_PACKET` with explicit `argtypes`, `wValue=high16(address)` and `wIndex=low16(address)`; no standalone hardware replay was performed.

The five legacy `split_led_payload()` writes address `E300/E309/E324/E33F/E348`, totaling 132 bytes. They do **not** overlap the captured static four-region `E980/E983/E986/E989` RGB writes (12 RGB bytes), and this vendor trace is not evidence for individually addressable 44-zone streaming. The `vendor_adapter.py` dry-run builder exposes the 29 static writes while explicitly rejecting any attempted conversion from the 132-byte live frame. A full vendor-captured `Ec_WriteRegs` static-on sequence was compared byte-for-byte against the builder: 29/29 ordered entries matched.

## Current hypotheses

1. **High confidence:** Ambiglow mode/configuration is exposed through VCP codes `E2A019..E2A01E`; the current project has not implemented this control layer.
2. **Medium confidence:** The full 44-zone RGB payload is handled by the ENE effect engine and may use HID/ENE native writes only when `ENEEffectEnable` or a visual effect is active.
3. **Medium confidence:** The project's direct WinUSB path may be the wrong interface/backend for the live effect engine, because vendor discovery explicitly reports HID `MI_01` and DDC/CI activity.
4. **Low confidence:** A single raw `Ec_WriteRegs` call is sufficient for frame application. The vendor lifecycle may require mode/enable/parameter calls before frame writes.

## Next controlled actions

1. Enable one harmless static vendor effect or change one Ambiglow VCP field only.
2. Record the trace line count before/after.
3. Record new DDC/CI log lines and any `Ec_*`, WinUSB, or HID events.
4. Compare the resulting physical LED state.
5. Only after that derive a replay payload.

## Security note

The vendor config contains an account token. It was intentionally not copied into this evidence file or chat.
