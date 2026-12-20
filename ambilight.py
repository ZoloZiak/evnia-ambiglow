"""Direct 60 FPS WinUSB per-LED Ambilight driver + Live Studio for Philips Evnia 49M2C8900.

Features:
- Direct WinUSB control of ENE 6K7732 (VID_0CF2&PID_B201, register 0xE300 + 0xE020..0xE05F).
- Proactive weighted-depth + peak/mean zone sampling so approaching light blooms early.
- Color temperature (f.lux compensation), RGB gains, saturation boost, and gamma curve.
- Auto pillarbox detection for 21:9/16:9 content on 32:9.
- Live Web Studio at http://127.0.0.1:8765 showing captured frame, 44 LED zones, and live tuning.
"""
import base64
import ctypes
import ctypes.wintypes as wt
import io
import json
import os
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import dxcam
import numpy as np
from PIL import Image
from edge_sampler import sample_edge_zone
from evnia_ambiglow.profiles import apply_profile, profile_config, smoothing_steps

BASE_DIR = Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config.json"
STUDIO_HTML_PATH = BASE_DIR / "studio.html"

EVNIA_GUID = "{6987B675-8CBC-4BD3-A557-C627CEA223DC}"
REG_LED_BUFFER = 0xE300
TOTAL_LEDS = 44
STUDIO_PORT = 8765

DEFAULT_CONFIG = {
    "profile": "static",
    "mode": "static",
    "sharp_edges": False,
    "attack_alpha": 0.0,
    "num_left": 10,
    "num_top": 24,
    "num_right": 10,
    "flip_left": False,
    "flip_top": False,
    "flip_right": False,
    "zone_depth": 0.15,      # 0.05..0.45 inward sampling depth for 45° perimeter LEDs (0..23)
    "center_width": 0.70,    # 0.20..1.00 horizontal span sampled by rear background bar (24..43)
    "stand_start": 31,       # first LED index occluded by VESA/stand mount (24..43)
    "stand_end": 36,         # last LED index occluded by VESA/stand mount (24..43)
    "stand_dim": 0.25,       # dimming factor for occluded LEDs behind the stand
    "stand_boost": 1.25,     # brightness boost for the 2 LEDs right above/below the stand
    "peak_weight": 0.12,     # 0.0=pure mean, 1.0=90th percentile peak
    "smooth_alpha": 0.65,    # 0.1..1.0 temporal responsiveness
    "led_hz": 120,           # USB LED refresh rate (interpolates between 30 FPS DXGI frames)
    "brightness": 1.0,       # 0.1..1.5
    "gamma": 1.80,           # 0.5..2.8 (>1.0 keeps dark scenes dark on LEDs)
    "black_floor": 12,       # 0..30 (pixels darker than this are treated as black)
    "saturation": 1.35,      # 0.5..2.0
    "kelvin": 4500,          # 1200K .. 6500K (used when auto_flux is OFF)
    "auto_flux": True,       # Read live 5x5 color matrix from Windows Magnification API (f.lux)
    "gain_r": 1.0,
    "gain_g": 1.0,
    "gain_b": 1.0,
    "idle_rgb": [108, 0, 0],
    "target_fps": 30,
    "force_live": False,
}

state_lock = threading.Lock()
config = dict(DEFAULT_CONFIG)
if CONFIG_PATH.exists():
    try:
        config.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    except Exception:
        pass
config = apply_profile(config, config.get("profile", "static"))

live_state = {
    "fg_proc": "",
    "mode": "static",
    "fps": 0.0,
    "active_bounds": [0, 5120],
    "flux_white": [1.0, 1.0, 1.0],
    "leds": [[108, 0, 0]] * TOTAL_LEDS,
    "preview_jpg_b64": "",
    "capture_frames": 0,
    "capture_fresh_frames": 0,
    "capture_repeated_frames": 0,
    "capture_last_timestamp": None,
    "health": "starting",
}
test_override = {"until": 0.0, "leds": None}
last_studio_poll = 0.0

setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
winusb = ctypes.WinDLL("winusb", use_last_error=True)
user32 = ctypes.windll.user32
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

try:
    mag_dll = ctypes.WinDLL("magnification", use_last_error=True)
    mag_dll.MagInitialize()
except Exception:
    mag_dll = None

_flux_mat_3x3 = np.eye(3, dtype=np.float32)
_flux_last_poll = 0.0


def poll_flux_matrix() -> np.ndarray:
    global _flux_mat_3x3, _flux_last_poll
    now = time.time()
    if mag_dll is not None and now - _flux_last_poll > 0.4:
        _flux_last_poll = now
        mat = (ctypes.c_float * 25)()
        if mag_dll.MagGetFullscreenColorEffect(ctypes.byref(mat)):
            arr = np.array(list(mat), dtype=np.float32).reshape(5, 5)[:3, :3]
            if np.any(arr):
                _flux_mat_3x3 = arr
    return _flux_mat_3x3


def classify_capture_timestamp(previous: float | None, current: float) -> str:
    """Classify a DXCam producer timestamp without inspecting frame pixels."""
    return "fresh" if previous is None or current > previous else "repeated"


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_str(cls, s: str) -> "GUID":
        u = uuid.UUID(s)
        return cls(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", wt.DWORD),
        ("Reserved", ctypes.POINTER(ctypes.c_ulong)),
    ]


class WINUSB_SETUP_PACKET(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("RequestType", ctypes.c_ubyte),
        ("Request", ctypes.c_ubyte),
        ("Value", ctypes.c_ushort),
        ("Index", ctypes.c_ushort),
        ("Length", ctypes.c_ushort),
    ]


setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID), wt.DWORD, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)
]
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA), ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.c_void_p
]
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
kernel32.CreateFileW.restype = wt.HANDLE
kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE]
winusb.WinUsb_Initialize.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
winusb.WinUsb_Free.argtypes = [ctypes.c_void_p]
winusb.WinUsb_ControlTransfer.argtypes = [
    ctypes.c_void_p, WINUSB_SETUP_PACKET, ctypes.c_void_p, wt.ULONG, ctypes.POINTER(wt.ULONG), ctypes.c_void_p
]


class EvniaWinUSB:
    def __init__(self) -> None:
        self.hfile = None
        self.wh = ctypes.c_void_p()
        self.just_reconnected = False
        self.retry_after = 0.0
        self.try_open()

    def is_open(self) -> bool:
        return bool(self.wh)

    def try_open(self) -> bool:
        if time.monotonic() < self.retry_after:
            return False
        self.close()
        try:
            self.open()
            self.just_reconnected = True
            live_state["hardware"] = "USB otvorené"
            return True
        except Exception as exc:
            live_state["hardware"] = str(exc)
            self.retry_after = time.monotonic() + 1
            return False

    def open(self) -> None:
        g = GUID.from_str(EVNIA_GUID)
        hdev = setupapi.SetupDiGetClassDevsW(ctypes.byref(g), None, None, 0x12)
        if not hdev or hdev == ctypes.c_void_p(-1).value:
            raise RuntimeError("SetupDiGetClassDevsW failed")
        try:
            did = SP_DEVICE_INTERFACE_DATA()
            did.cbSize = ctypes.sizeof(did)
            if not setupapi.SetupDiEnumDeviceInterfaces(hdev, None, ctypes.byref(g), 0, ctypes.byref(did)):
                raise RuntimeError("Evnia WinUSB interface not found")
            req_sz = wt.DWORD()
            setupapi.SetupDiGetDeviceInterfaceDetailW(hdev, ctypes.byref(did), None, 0, ctypes.byref(req_sz), None)
            buf = ctypes.create_string_buffer(req_sz.value)
            ctypes.cast(buf, ctypes.POINTER(wt.DWORD))[0] = 8
            setupapi.SetupDiGetDeviceInterfaceDetailW(hdev, ctypes.byref(did), buf, req_sz.value, None, None)
            path = ctypes.wstring_at(ctypes.addressof(buf) + 4)
        finally:
            setupapi.SetupDiDestroyDeviceInfoList(hdev)

        h = kernel32.CreateFileW(path, 0xC0000000, 3, None, 3, 0x40000000, None)
        if h == wt.HANDLE(-1).value:
            raise RuntimeError(f"CreateFileW failed (err={ctypes.get_last_error()}). Is EvniaServe running?")
        wh = ctypes.c_void_p()
        if not winusb.WinUsb_Initialize(h, ctypes.byref(wh)):
            kernel32.CloseHandle(h)
            raise RuntimeError(f"WinUsb_Initialize failed (err={ctypes.get_last_error()})")
        self.hfile = h
        self.wh = wh

    def write_reg(self, addr: int, data: bytes) -> bool:
        if not self.wh and not self.try_open():
            return False
        pkt = WINUSB_SETUP_PACKET(0x40, 0x80, addr >> 16, addr & 0xFFFF, len(data))
        arr = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
        xfer = wt.ULONG()
        ok = bool(winusb.WinUsb_ControlTransfer(self.wh, pkt, arr, len(data), ctypes.byref(xfer), None))
        if not ok or xfer.value != len(data):
            live_state['hardware'] = f'USB zápis zlyhal: {xfer.value}/{len(data)} B, chyba {ctypes.get_last_error()}'
            self.close()
            self.retry_after = time.monotonic() + 1
            return False
        live_state['hardware'] = 'USB zápis OK'
        return True

    def write_leds(self, rgb_bytes: bytes) -> bool:
        """Write the 44xRGB buffer using EvniaServe's real 5-chunk protocol.

        The monitor accepts the 132-byte LED frame only as these writes:
        0xE300/9, 0xE309/27, 0xE324/27, 0xE33F/9, 0xE348/60.
        A single 132-byte transfer reports USB success but updates only the
        first physical block, which is why only the upper-left LEDs lit.
        """
        if len(rgb_bytes) != TOTAL_LEDS * 3:
            return False
        chunks = ((0xE300, 9), (0xE309, 27), (0xE324, 27), (0xE33F, 9), (0xE348, 60))
        pos = 0
        for addr, size in chunks:
            if not self.write_reg(addr, rgb_bytes[pos:pos + size]):
                return False
            pos += size
        return True

    def set_mode_static(self, r: int, g: int, b: int) -> None:
        self.write_reg(0x0023, b"\x04")
        for base in (0xE020, 0xE030, 0xE040, 0xE050):
            self.write_reg(base + 1, b"\x01")
            self.write_reg(base + 0, b"\x00")
            self.write_reg(base + 2, b"\x00")
            self.write_reg(base + 3, b"\x00")
            self.write_reg(base + 9, b"\x04")
        rgb = bytes([r, g, b])
        for addr in (0xE980, 0xE983, 0xE986, 0xE989):
            self.write_reg(addr, rgb)
        for base in (0xE020, 0xE030, 0xE040, 0xE050):
            self.write_reg(base + 0x0F, b"\x01")

    def set_mode_direct(self) -> None:
        self.write_reg(0x0023, b"\x04")
        for base in (0xE020, 0xE030, 0xE040, 0xE050):
            self.write_reg(base + 1, b"\x0e")
            self.write_reg(base + 0, b"\x00")
            self.write_reg(base + 2, b"\x00")
            self.write_reg(base + 3, b"\x00")
            self.write_reg(base + 9, b"\x00")
        for addr in (0xE980, 0xE983, 0xE986, 0xE989):
            self.write_reg(addr, b"\x00\x00\x00")
        for base in (0xE020, 0xE030, 0xE040, 0xE050):
            self.write_reg(base + 0x0F, b"\x01")

    def close(self) -> None:
        if self.wh:
            winusb.WinUsb_Free(self.wh)
            self.wh = ctypes.c_void_p()
        if self.hfile is not None:
            kernel32.CloseHandle(self.hfile)
            self.hfile = None


def read_live_flux_kelvin() -> int:
    """Derive live f.lux Kelvin from MagGetFullscreenColorEffect diagonal (tracks slider & smooth transitions)."""
    import winreg
    late = 1200.0
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Michael Herf\flux\Preferences") as k:
            val, _ = winreg.QueryValueEx(k, "Late")
            late = max(1200.0, min(6500.0, float(val)))
    except OSError:
        pass

    mat3 = poll_flux_matrix()
    b_diag = float(mat3[2, 2])
    # b_diag is 1.000 at 6500K (off) and 0.4281 at full Late (1200K)
    strength = max(0.0, min(1.0, (1.0 - b_diag) / (1.0 - 0.4281)))
    k_val = 6500.0 - strength * (6500.0 - late)
    return int(round(k_val))


def kelvin_to_rgb_mult(kelvin: float) -> np.ndarray:
    t = np.clip(kelvin, 2000, 6500) / 100.0
    if t <= 66:
        r = 255.0
        g = 99.4708025861 * np.log(t) - 161.1195681661
        b = 0.0 if t <= 19 else 138.5177312231 * np.log(t - 10) - 305.0447927307
    else:
        r, g, b = 255.0, 255.0, 255.0
    return np.clip(np.array([r, g, b], dtype=np.float32) / 255.0, 0.05, 1.0)


def get_foreground_process_name() -> str:
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return ""
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    hproc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not hproc:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(512)
        size = wt.DWORD(len(buf))
        if kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value).lower()
    finally:
        kernel32.CloseHandle(hproc)
    return ""


def find_evnia_output_idx() -> int | None:
    import re
    for attempt in range(2):
        try:
            if attempt:
                # DXFactory() returns the stale singleton; re-enumerate its outputs.
                # Called only with no camera active.
                dxcam.__factory.__init__()
            match = re.search(r"Device\[0\] Output\[(\d+)\]: Res:\(5120,\s*1440\)", dxcam.output_info())
            if match:
                return int(match[1])
        except Exception:
            # One stale factory or a missing panel must not abort the retry.
            continue
    return None


def should_reset_capture(seconds_without_frame: float, limit: float = 8.0) -> bool:
    """A missing panel and a dead DXGI output look the same: no frames.

    After `limit` seconds the camera has to be dropped so the output list is
    rebuilt. Short gaps must return False, otherwise the loop flaps.
    """
    return float(seconds_without_frame) >= float(limit)


def detect_active_x_bounds(small_bgr: np.ndarray) -> tuple[int, int]:
    w = small_bgr.shape[1]
    col_max = small_bgr.max(axis=(0, 2))
    non_black = np.where(col_max > 14)[0]
    if len(non_black) < 10:
        return 0, w
    x0 = int(non_black[0])
    x1 = int(non_black[-1]) + 1
    if x1 - x0 < w // 4:
        return 0, w
    return x0, x1


def peak90_u8(pixels: np.ndarray) -> np.ndarray:
    """Linear 90th percentile for N x 3 pixels, without generic quantile dispatch."""
    lo, rem = divmod(9 * (len(pixels) - 1), 10)
    hi = lo + bool(rem)
    ordered = np.partition(pixels.T, (lo, hi), axis=-1)
    lower = ordered[:, lo].astype(np.float32)
    return lower + (ordered[:, hi] - lower) * (rem / 10.0)


def sample_zone_color(patch_bgr: np.ndarray, weights_2d: np.ndarray, peak_weight: float) -> np.ndarray:
    if patch_bgr.size == 0:
        return np.zeros(3, dtype=np.float32)
    flat = patch_bgr.reshape(-1, 3).astype(np.float32)
    w = weights_2d.reshape(-1, 1)
    w_mean = (flat * w).sum(axis=0) / (w.sum() + 1e-6)
    if peak_weight > 0.01:
        p90 = peak90_u8(patch_bgr.reshape(-1, 3))
        bgr = w_mean * (1.0 - peak_weight) + p90 * peak_weight
    else:
        bgr = w_mean
    return bgr[::-1]


def apply_color_pipeline(leds_rgb: np.ndarray, cfg: dict) -> np.ndarray:
    floor = float(cfg.get("black_floor", 12))
    if floor > 0:
        leds_rgb = np.maximum(0.0, leds_rgb - floor) * (255.0 / max(1.0, 255.0 - floor))
    x = np.clip(leds_rgb / 255.0, 0.0, 1.0)
    gamma = float(cfg.get("gamma", 1.80))
    if abs(gamma - 1.0) > 1e-3:
        x = np.power(x, gamma)
    sat = float(cfg.get("saturation", 1.35))
    if abs(sat - 1.0) > 1e-3:
        luma = 0.2126 * x[:, 0:1] + 0.7152 * x[:, 1:2] + 0.0722 * x[:, 2:3]
        x = np.clip(luma + (x - luma) * sat, 0.0, 1.0)
    k_val = float(cfg.get("kelvin", 4500))
    if cfg.get("auto_flux", True):
        k_val = float(read_live_flux_kelvin())
    k_mult = kelvin_to_rgb_mult(k_val)
    gains = np.array([cfg.get("gain_r", 1.0), cfg.get("gain_g", 1.0), cfg.get("gain_b", 1.0)], dtype=np.float32)
    x = x * k_mult * gains * float(cfg.get("brightness", 1.0)) * (0.45 if cfg.get('profile') == 'office' else 1.0)
    return np.clip(x * 255.0, 0, 255)


def sample_44_leds(frame_bgra: np.ndarray, cfg: dict) -> tuple[np.ndarray, tuple[int, int], np.ndarray]:
    """Map 44 Evnia 49M2C8900 LEDs (front view):
    - 0..2   (3 LEDs):  Right edge, bottom -> top
    - 3..20  (18 LEDs): Top edge, right -> left
    - 21..23 (3 LEDs):  Left edge, top -> bottom
    - 24..43 (20 LEDs): Center vertical bar, top -> bottom
    """
    small = frame_bgra[::32, ::32, :3]
    x0, x1 = detect_active_x_bounds(small)
    active = small[:, x0:x1, :]
    ah, aw, _ = active.shape

    depth = float(cfg.get("zone_depth", 0.22))
    peak_w = float(cfg.get("peak_weight", 0.35))

    band_y = max(4, int(ah * depth))
    band_x = max(4, int(aw * depth * 0.7))

    leds = np.zeros((TOTAL_LEDS, 3), dtype=np.float32)
    edge_sample = sample_edge_zone if cfg.get("sharp_edges", False) else sample_zone_color

    # 0..2: Right edge, bottom -> top (3 LEDs)
    ys_r = np.linspace(band_y if cfg.get('sharp_edges') else 0, ah, 4, dtype=int)
    w_rx = np.linspace(0.2, 1.0, band_x, dtype=np.float32)[None, :]
    for i in range(3):
        idx_y = i if cfg.get("flip_right") else (2 - i)
        patch = active[ys_r[idx_y]:ys_r[idx_y + 1], aw - band_x:, :]
        leds[i] = edge_sample(patch, np.broadcast_to(w_rx, patch.shape[:2])) if cfg.get("sharp_edges", False) else edge_sample(patch, np.broadcast_to(w_rx, patch.shape[:2]), peak_w)

    # 3..20: Top edge, right -> left (18 LEDs, with center gap between 11 and 12)
    # 3..11 (9 LEDs) = right half (55%..100%), 12..20 (9 LEDs) = left half (0%..45%)
    xs_top_l = np.linspace(0, int(aw * 0.45), 10, dtype=int)
    xs_top_r = np.linspace(int(aw * 0.55), aw, 10, dtype=int)
    w_ty = np.linspace(1.0, 0.2, band_y, dtype=np.float32)[:, None]
    for i in range(9):
        # 3..11: right -> center-right
        idx_r = i if cfg.get("flip_top") else (8 - i)
        patch_r = active[:band_y, xs_top_r[idx_r]:xs_top_r[idx_r + 1], :]
        leds[3 + i] = edge_sample(patch_r, np.broadcast_to(w_ty, patch_r.shape[:2])) if cfg.get("sharp_edges", False) else edge_sample(patch_r, np.broadcast_to(w_ty, patch_r.shape[:2]), peak_w)
        # 12..20: center-left -> left
        idx_l = i if cfg.get("flip_top") else (8 - i)
        patch_l = active[:band_y, xs_top_l[idx_l]:xs_top_l[idx_l + 1], :]
        leds[12 + i] = edge_sample(patch_l, np.broadcast_to(w_ty, patch_l.shape[:2])) if cfg.get("sharp_edges", False) else edge_sample(patch_l, np.broadcast_to(w_ty, patch_l.shape[:2]), peak_w)

    # 21..23: Left edge, top -> bottom (3 LEDs)
    ys_l = np.linspace(band_y if cfg.get('sharp_edges') else 0, ah, 4, dtype=int)
    w_lx = np.linspace(1.0, 0.2, band_x, dtype=np.float32)[None, :]
    for i in range(3):
        idx_y = (2 - i) if cfg.get("flip_left") else i
        patch = active[ys_l[idx_y]:ys_l[idx_y + 1], :band_x, :]
        leds[21 + i] = edge_sample(patch, np.broadcast_to(w_lx, patch.shape[:2])) if cfg.get("sharp_edges", False) else edge_sample(patch, np.broadcast_to(w_lx, patch.shape[:2]), peak_w)

    # 24..43: Center vertical bar (rear-facing ambient wash, wide horizontal horizon)
    cw = max(0.15, min(1.0, float(cfg.get("center_width", 0.70))))
    cx0 = int(aw * (0.5 - cw * 0.5))
    cx1 = max(cx0 + 4, int(aw * (0.5 + cw * 0.5)))
    span_w = cx1 - cx0
    # Center-weighted horizontal profile (1.0 in middle -> 0.35 at outer edges of span)
    x_rel = np.linspace(-1.0, 1.0, span_w, dtype=np.float32)
    w_cx = (0.35 + 0.65 * np.exp(-1.5 * x_rel * x_rel))[None, :]
    ys_c = np.linspace(0, ah, 21, dtype=int)
    bg_peak_w = peak_w * 0.3  # calmer diffuse background wash
    for i in range(20):
        patch = active[ys_c[i]:ys_c[i + 1], cx0:cx1, :]
        leds[24 + i] = sample_zone_color(patch, np.broadcast_to(w_cx, patch.shape[:2]), bg_peak_w)

    processed = apply_color_pipeline(leds, cfg)

    # Stand mount shadow compensation on rear bar (24..43)
    s0 = int(cfg.get("stand_start", 31))
    s1 = int(cfg.get("stand_end", 36))
    # UI sliders can cross; normalize instead of silently disabling compensation.
    s0, s1 = min(s0, s1), max(s0, s1)
    s0 = max(24, min(43, s0))
    s1 = max(24, min(43, s1))
    s_dim = float(cfg.get("stand_dim", 0.25))
    s_boost = float(cfg.get("stand_boost", 1.25))
    if 24 <= s0 <= s1 <= 43:
        processed[s0:s1 + 1] *= s_dim
        for adj in (s0 - 2, s0 - 1, s1 + 1, s1 + 2):
            if 24 <= adj <= 43:
                processed[adj] = np.clip(processed[adj] * s_boost, 0, 255)

    return processed, (x0 * 32, x1 * 32), small


def encode_preview_jpg(small_bgr: np.ndarray) -> str:
    img = Image.fromarray(small_bgr[:, :, ::-1]).resize((256, 72), Image.Resampling.BILINEAR)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=65)
    return base64.b64encode(buf.getvalue()).decode("ascii")


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code: int, ctype: str, body: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/index"):
            html = STUDIO_HTML_PATH.read_bytes() if STUDIO_HTML_PATH.exists() else b"<h1>studio.html missing</h1>"
            self._send(200, "text/html; charset=utf-8", html)
        elif self.path == "/api/state":
            global last_studio_poll
            last_studio_poll = time.time()
            with state_lock:
                payload = {"state": live_state, "config": config}
            self._send(200, "application/json", json.dumps(payload).encode("utf-8"))
        else:
            self._send(404, "text/plain", b"Not found")

    def do_POST(self):
        ln = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(ln) if ln > 0 else b"{}"
        data = json.loads(body.decode("utf-8"))
        if self.path == "/api/config":
            with state_lock:
                if "profile" in data:
                    config.update(profile_config(data["profile"]))
                for k, v in data.items():
                    if k in DEFAULT_CONFIG:
                        config[k] = v
                if "stand_start" in data or "stand_end" in data:
                    a = int(config.get("stand_start", 31))
                    b = int(config.get("stand_end", 36))
                    config["stand_start"], config["stand_end"] = sorted((max(24, min(43, a)), max(24, min(43, b))))
                CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")
                cfg_copy = dict(config)
            self._send(200, "application/json", json.dumps({"ok": True, "config": cfg_copy}).encode("utf-8"))
        elif self.path == "/api/test_led":
            arr = np.zeros((TOTAL_LEDS, 3), dtype=np.uint8)
            frame = data.get("frame")
            if frame is not None:
                # Full-frame override: [[r,g,b], ...] up to TOTAL_LEDS entries.
                # Lets a client drive arbitrary patterns (rainbow sweep, per-zone
                # diagnostics) without adding an animation loop to the daemon.
                for i, px in enumerate(frame[:TOTAL_LEDS]):
                    arr[i] = [max(0, min(255, int(c))) for c in px[:3]]
                test_override["leds"] = arr
                test_override["until"] = time.time() + float(data.get("duration", 1.5))
                self._send(200, "application/json", b'{"ok":true}')
                return
            idx = int(data.get("index", -1))
            side = data.get("side")
            if 0 <= idx < TOTAL_LEDS:
                arr[idx] = [0, 255, 120]
            elif side == "right":
                arr[0:3] = [255, 120, 0]
            elif side == "top":
                arr[3:21] = [0, 255, 100]
            elif side == "left":
                arr[21:24] = [0, 200, 255]
            elif side == "center":
                arr[24:44] = [180, 80, 255]
            test_override["leds"] = arr
            test_override["until"] = time.time() + float(data.get("duration", 1.5))
            self._send(200, "application/json", b'{"ok":true}')
        else:
            self._send(404, "text/plain", b"Not found")


def main() -> None:
    srv = ThreadingHTTPServer(("127.0.0.1", STUDIO_PORT), StudioHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    dev = EvniaWinUSB()
    cam = None
    cam_running = False
    active_cap_fps = 0

    def ensure_cam():
        nonlocal cam, cam_running
        if cam is not None:
            return cam
        idx = find_evnia_output_idx()
        if idx is None:
            return None
        try:
            cam = dxcam.create(output_idx=idx, output_color="BGRA")
            cam_running = False
            return cam
        except Exception:
            cam = None
            cam_running = False
            return None

    def drop_cam():
        nonlocal cam, cam_running
        if cam is not None:
            try:
                if cam_running:
                    cam.stop()
                cam.release()
            except Exception:
                pass
        cam = None
        cam_running = False

    with state_lock:
        idle = np.array(config["idle_rgb"], dtype=np.float32)
    current = np.tile(idle, (TOTAL_LEDS, 1))
    if dev.is_open():
        dev.set_mode_static(int(idle[0]), int(idle[1]), int(idle[2]))
    direct_active = False
    last_preview_ts = 0.0
    last_sample_ts = 0.0
    target = current.copy()
    last_sent_bytes = b""
    last_capture_timestamp = None
    fps_ema = 0.0
    last_frame_mono = time.monotonic()

    try:
        while True:
            t0 = time.perf_counter()
            proc = get_foreground_process_name()
            with state_lock:
                cfg = dict(config)
            # The selected profile is the source of truth; foreground/VLC is only
            # a backwards-compatible live override when explicitly requested.
            want_direct = (cfg.get("mode") == "live") or (time.time() < test_override["until"])

            if time.time() < test_override["until"] and test_override["leds"] is not None:
                if not direct_active:
                    dev.set_mode_direct()
                    direct_active = True
                arr = test_override["leds"]
                dev.write_leds(arr.tobytes())
                with state_lock:
                    live_state["fg_proc"] = proc
                    live_state["mode"] = "test"
                    live_state["leds"] = arr.tolist()
                time.sleep(0.05)
                continue

            if want_direct:
                if ensure_cam() is None:
                    live_state.update(
                        mode='waiting',
                        capture='Čakám na výstup Evnie 5120 × 1440',
                        fps=0.0,
                        health='waiting_for_output',
                    )
                    time.sleep(1.0)
                    continue
                cap_fps = max(15, int(cfg.get("target_fps", 30)))
                led_hz = max(cap_fps, int(cfg.get("led_hz", 120)))
                # DXCam bakes target_fps into start(); without this the config
                # value only ever applied on the very first start, so editing
                # target_fps at runtime silently did nothing.
                if cam_running and cap_fps != active_cap_fps:
                    try:
                        cam.stop()
                    except Exception:
                        pass
                    cam_running = False
                if not cam_running:
                    try:
                        cam.start(target_fps=cap_fps, video_mode=True)
                        cam_running = True
                        active_cap_fps = cap_fps
                    except Exception:
                        drop_cam()
                        time.sleep(1.0)
                        continue
                if not direct_active or getattr(dev, "just_reconnected", False):
                    if dev.is_open() or dev.try_open():
                        dev.just_reconnected = False
                        dev.set_mode_direct()
                        direct_active = True
                        last_sent_bytes = b""

                now_perf = time.perf_counter()
                if now_perf - last_sample_ts >= (1.0 / cap_fps):
                    try:
                        captured = cam.get_latest_frame(with_timestamp=True)
                    except Exception as exc:
                        live_state.update(capture=str(exc), fps=0.0, health='capture_stalled')
                        drop_cam()
                        last_frame_mono = time.monotonic()
                        continue
                    if captured is not None:
                        frame, capture_timestamp = captured
                        freshness = classify_capture_timestamp(last_capture_timestamp, capture_timestamp)
                        last_capture_timestamp = capture_timestamp
                        with state_lock:
                            live_state["capture_frames"] += 1
                            live_state["capture_last_timestamp"] = capture_timestamp
                            live_state[f"capture_{freshness}_frames"] += 1
                        last_frame_mono = time.monotonic()
                        live_state['capture'] = f'{frame.shape[1]} × {frame.shape[0]}'
                        live_state['health'] = 'live'
                        target, bounds, small = sample_44_leds(frame, cfg)
                        dt_s = max(now_perf - last_sample_ts, 1e-3)
                        fps_ema = fps_ema * 0.9 + (1.0 / dt_s) * 0.1
                        last_sample_ts = now_perf
                        now = time.time()
                        b64 = None
                        if (now - last_studio_poll < 3.0) and (now - last_preview_ts > 0.15):
                            b64 = encode_preview_jpg(small)
                            last_preview_ts = now
                        with state_lock:
                            live_state["fg_proc"] = proc
                            live_state["mode"] = "direct"
                            live_state["fps"] = round(fps_ema, 1)
                            live_state["active_bounds"] = list(bounds)
                            live_state["flux_white"] = [read_live_flux_kelvin()]
                            if b64 is not None:
                                live_state["preview_jpg_b64"] = b64
                    elif should_reset_capture(time.monotonic() - last_frame_mono):
                        drop_cam()
                        last_frame_mono = time.monotonic()
                        live_state["health"] = "capture_stalled"

                # 120 Hz asymmetric attack/decay interpolation (fast flash attack, smooth fade-out)
                step_decay, step_attack = smoothing_steps(cfg, cap_fps, led_hz)
                rising = target > current
                step_a = np.where(rising, step_attack, step_decay)
                current = current * (1.0 - step_a) + target * step_a
                u8 = np.clip(current, 0, 255).astype(np.uint8)
                raw = u8.tobytes()
                if direct_active and raw != last_sent_bytes:
                    if not dev.write_leds(raw):
                        direct_active = False
                        last_sent_bytes = b''
                        live_state['health'] = 'usb_down'
                        continue
                    live_state['hardware'] = 'USB: potvrdený zápis 44 zón'
                    last_sent_bytes = raw
                    with state_lock:
                        live_state["leds"] = u8.tolist()

                led_dt = 1.0 / led_hz
                elapsed = time.perf_counter() - t0
                if elapsed < led_dt:
                    time.sleep(led_dt - elapsed)
            else:
                if cam_running:
                    cam.stop()
                    cam_running = False
                idle_arr = np.array(cfg["idle_rgb"], dtype=np.float32)
                if not dev.is_open() or direct_active or not np.allclose(current[0], idle_arr) or getattr(dev, "just_reconnected", False):
                    if dev.is_open() or dev.try_open():
                        dev.just_reconnected = False
                        dev.set_mode_static(int(idle_arr[0]), int(idle_arr[1]), int(idle_arr[2]))
                        current = np.tile(idle_arr, (TOTAL_LEDS, 1))
                        direct_active = False
                now = time.time()
                b64 = None
                bounds = [0, 5120]
                if (now - last_studio_poll < 3.0) and (now - last_preview_ts > 0.25):
                    if ensure_cam() is not None:
                        try:
                            frame = cam.grab()
                        except Exception:
                            drop_cam()
                            frame = None
                        if frame is not None:
                            _, bounds, small = sample_44_leds(frame, cfg)
                            b64 = encode_preview_jpg(small)
                            last_preview_ts = now
                with state_lock:
                    live_state["fg_proc"] = proc
                    live_state["mode"] = "static"
                    live_state["health"] = "static"
                    live_state["fps"] = 0.0
                    live_state["active_bounds"] = list(bounds)
                    live_state["leds"] = current.astype(int).tolist()
                    if b64 is not None:
                        live_state["preview_jpg_b64"] = b64
                time.sleep(0.35)
    finally:
        try:
            idle_arr = config["idle_rgb"]
            dev.set_mode_static(int(idle_arr[0]), int(idle_arr[1]), int(idle_arr[2]))
        except Exception:
            pass
        drop_cam()
        dev.close()


if __name__ == "__main__":
    main()
