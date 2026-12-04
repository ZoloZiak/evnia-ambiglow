"""Direct 60 FPS WinUSB per-LED Ambilight driver for Philips Evnia 49M2C8900 (VID_0CF2&PID_B201).

- Outside VLC: holds static red (108, 0, 0) across all 44 LEDs.
- Inside VLC: captures the 5120x1440 monitor via DXGI (dxcam), auto-detects 21:9/16:9 pillarboxes
  on the 32:9 screen, samples 44 edge zones (10 left, 24 top, 10 right), and writes directly
  to ENE 6K7732 register 0xe300 (~1 ms WinUSB latency).
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import time
import uuid

import dxcam
import numpy as np

# --- Monitor & LED geometry ---
EVNIA_GUID = "{6987B675-8CBC-4BD3-A557-C627CEA223DC}"
REG_LED_BUFFER = 0xE300
NUM_LEFT = 10
NUM_TOP = 24
NUM_RIGHT = 10
TOTAL_LEDS = NUM_LEFT + NUM_TOP + NUM_RIGHT  # 44 LEDs -> 132 bytes

IDLE_COLOR = np.array([108, 0, 0], dtype=np.float32)
TARGET_FPS = 60
SMOOTH_ALPHA = 0.45  # 1.0 = raw/instant, lower = smoother transitions
BRIGHTNESS = 1.0     # 0.0 .. 1.0

# --- Win32 / WinUSB bindings ---
setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
winusb = ctypes.WinDLL("winusb", use_last_error=True)
user32 = ctypes.windll.user32

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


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
        self.open()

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
            err = ctypes.get_last_error()
            raise RuntimeError(f"CreateFileW failed (err={err}). Is EvniaServe still running?")
        wh = ctypes.c_void_p()
        if not winusb.WinUsb_Initialize(h, ctypes.byref(wh)):
            kernel32.CloseHandle(h)
            raise RuntimeError(f"WinUsb_Initialize failed (err={ctypes.get_last_error()})")
        self.hfile = h
        self.wh = wh

    def write_reg(self, addr: int, data: bytes) -> bool:
        pkt = WINUSB_SETUP_PACKET(0x40, 0x80, addr >> 16, addr & 0xFFFF, len(data))
        arr = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
        xfer = wt.ULONG()
        return bool(winusb.WinUsb_ControlTransfer(self.wh, pkt, arr, len(data), ctypes.byref(xfer), None))

    def write_leds(self, rgb_bytes: bytes) -> bool:
        return self.write_reg(REG_LED_BUFFER, rgb_bytes)

    def set_mode_static(self, r: int, g: int, b: int) -> None:
        self.write_reg(0x0023, b"\x04")
        for base in (0xE020, 0xE030, 0xE040, 0xE050):
            self.write_reg(base + 1, b"\x01")  # StaticMode
            self.write_reg(base + 0, b"\x00")
            self.write_reg(base + 2, b"\x00")
            self.write_reg(base + 3, b"\x00")
            self.write_reg(base + 9, b"\x04")
        rgb = bytes([r, g, b])
        for addr in (0xE980, 0xE983, 0xE986, 0xE989):
            self.write_reg(addr, rgb)
        for base in (0xE020, 0xE030, 0xE040, 0xE050):
            self.write_reg(base + 0x0F, b"\x01")  # Commit

    def set_mode_direct(self) -> None:
        self.write_reg(0x0023, b"\x04")
        for base in (0xE020, 0xE030, 0xE040, 0xE050):
            self.write_reg(base + 1, b"\x0e")  # UserDefine (live 0xe300)
            self.write_reg(base + 0, b"\x00")
            self.write_reg(base + 2, b"\x00")
            self.write_reg(base + 3, b"\x00")
            self.write_reg(base + 9, b"\x00")
        for addr in (0xE980, 0xE983, 0xE986, 0xE989):
            self.write_reg(addr, b"\x00\x00\x00")
        for base in (0xE020, 0xE030, 0xE040, 0xE050):
            self.write_reg(base + 0x0F, b"\x01")  # Commit

    def close(self) -> None:
        if self.wh:
            winusb.WinUsb_Free(self.wh)
            self.wh = ctypes.c_void_p()
        if self.hfile is not None:
            kernel32.CloseHandle(self.hfile)
            self.hfile = None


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


def find_evnia_output_idx() -> int:
    for idx in range(4):
        try:
            cam = dxcam.create(output_idx=idx, output_color="BGRA")
            f = cam.grab()
            if f is not None and f.shape[1] >= 5120:
                cam.release()
                return idx
            cam.release()
        except Exception:
            pass
    return 1


def detect_active_x_bounds(small_bgr: np.ndarray) -> tuple[int, int]:
    """Find non-black horizontal bounds to ignore 21:9/16:9 pillarboxes on 32:9."""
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


def sample_44_leds(frame_bgra: np.ndarray) -> np.ndarray:
    """Downsample frame and compute 44 RGB zones (10 left, 24 top, 10 right)."""
    # Subsample 16x for speed (~320x90)
    small = frame_bgra[::16, ::16, :3]  # BGR
    h, w, _ = small.shape
    x0, x1 = detect_active_x_bounds(small)
    active = small[:, x0:x1, :]
    ah, aw, _ = active.shape

    band_y = max(4, ah // 8)
    band_x = max(4, aw // 10)

    leds = np.zeros((TOTAL_LEDS, 3), dtype=np.float32)

    # Left edge (bottom -> top, 10 LEDs)
    ys_left = np.linspace(0, ah, NUM_LEFT + 1, dtype=int)
    for i in range(NUM_LEFT):
        patch = active[ys_left[NUM_LEFT - 1 - i]:ys_left[NUM_LEFT - i], :band_x, :]
        bgr = patch.mean(axis=(0, 1))
        leds[i] = bgr[::-1]

    # Top edge (left -> right, 24 LEDs)
    xs_top = np.linspace(0, aw, NUM_TOP + 1, dtype=int)
    for i in range(NUM_TOP):
        patch = active[:band_y, xs_top[i]:xs_top[i + 1], :]
        bgr = patch.mean(axis=(0, 1))
        leds[NUM_LEFT + i] = bgr[::-1]

    # Right edge (top -> bottom, 10 LEDs)
    ys_right = np.linspace(0, ah, NUM_RIGHT + 1, dtype=int)
    for i in range(NUM_RIGHT):
        patch = active[ys_right[i]:ys_right[i + 1], aw - band_x:, :]
        bgr = patch.mean(axis=(0, 1))
        leds[NUM_LEFT + NUM_TOP + i] = bgr[::-1]

    return np.clip(leds * BRIGHTNESS, 0, 255)


def main() -> None:
    dev = EvniaWinUSB()
    out_idx = find_evnia_output_idx()
    cam = dxcam.create(output_idx=out_idx, output_color="BGRA")
    cam.start(target_fps=TARGET_FPS, video_mode=True)

    current = np.tile(IDLE_COLOR, (TOTAL_LEDS, 1))
    dev.set_mode_static(int(IDLE_COLOR[0]), int(IDLE_COLOR[1]), int(IDLE_COLOR[2]))
    in_vlc = False

    try:
        frame_dt = 1.0 / TARGET_FPS
        while True:
            t0 = time.perf_counter()
            proc = get_foreground_process_name()
            now_vlc = proc == "vlc.exe"

            if now_vlc:
                if not in_vlc:
                    dev.set_mode_direct()
                    in_vlc = True
                frame = cam.get_latest_frame()
                if frame is not None:
                    target = sample_44_leds(frame)
                    current = current * (1.0 - SMOOTH_ALPHA) + target * SMOOTH_ALPHA
                    dev.write_leds(current.astype(np.uint8).tobytes())
                elapsed = time.perf_counter() - t0
                if elapsed < frame_dt:
                    time.sleep(frame_dt - elapsed)
            else:
                if in_vlc:
                    dev.set_mode_static(int(IDLE_COLOR[0]), int(IDLE_COLOR[1]), int(IDLE_COLOR[2]))
                    current = np.tile(IDLE_COLOR, (TOTAL_LEDS, 1))
                    in_vlc = False
                time.sleep(0.25)
    finally:
        try:
            dev.set_mode_static(int(IDLE_COLOR[0]), int(IDLE_COLOR[1]), int(IDLE_COLOR[2]))
        except Exception:
            pass
        cam.stop()
        cam.release()
        dev.close()


if __name__ == "__main__":
    main()
