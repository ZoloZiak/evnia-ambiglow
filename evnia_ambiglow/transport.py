"""Dependency-free WinUSB transport for the Evnia monitor."""
import ctypes
import sys
from .core import split_led_payload

class LedTransport:
    def open(self): return False
    def send(self, rgb: bytes): raise NotImplementedError
    def close(self): pass

class UnavailableTransport(LedTransport):
    def __init__(self, reason='Hardware unavailable'): self.reason = reason
    def send(self, rgb): return False

class _SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [('cbSize', ctypes.c_uint32), ('InterfaceClassGuid', ctypes.c_byte * 16), ('Flags', ctypes.c_uint32), ('Reserved', ctypes.c_void_p)]

class _WINUSB_SETUP_PACKET(ctypes.Structure):
    _fields_ = [('RequestType', ctypes.c_ubyte), ('Request', ctypes.c_ubyte), ('Value', ctypes.c_ushort), ('Index', ctypes.c_ushort), ('Length', ctypes.c_ushort)]

class EvniaWinUSBTransport(LedTransport):
    VID, PID = 0x0CF2, 0xB201
    USB_DEVICE_GUID = bytes.fromhex('75b68769bc8cd34ba557c627cea223dc')
    def __init__(self, writer=None, setupapi=None, winusb=None, open_device=None, probe=True):
        self.writer, self.setupapi, self.winusb = writer, setupapi, winusb
        self.open_device = open_device or self._create_file
        self.probe = probe or any(value is not None for value in (writer, setupapi, winusb, open_device))
        self.available = writer is not None; self.reason = 'Hardware unavailable'
        self._handle = self._device_handle = None
        self._direct_initialized = False
        self._last_transfer_error = 0
        self._write_trace = []
    def _create_file(self, path):
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
        kernel32.CreateFileW.restype = ctypes.c_void_p
        return kernel32.CreateFileW(path, 0xC0000000, 3, None, 3, 0x40000000, None)
    def _find_path(self, info):
        guid = (ctypes.c_byte * 16).from_buffer_copy(self.USB_DEVICE_GUID); index = 0
        while True:
            data = _SP_DEVICE_INTERFACE_DATA(); data.cbSize = ctypes.sizeof(data)
            info_handle = ctypes.c_void_p(info)
            if not self.setupapi.SetupDiEnumDeviceInterfaces(info_handle, None, ctypes.byref(guid), index, ctypes.byref(data)): return None
            required = ctypes.c_uint32(); self.setupapi.SetupDiGetDeviceInterfaceDetailW(info_handle, ctypes.byref(data), None, 0, ctypes.byref(required), None)
            class Detail(ctypes.Structure): _fields_ = [('cbSize', ctypes.c_uint32), ('DevicePath', ctypes.c_wchar * max(1, required.value))]
            blob = Detail(); blob.cbSize = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if self.setupapi.SetupDiGetDeviceInterfaceDetailW(info_handle, ctypes.byref(data), ctypes.byref(blob), required.value, ctypes.byref(required), None):
                path = blob.DevicePath
                if f'VID_{self.VID:04X}' in path.upper() and f'PID_{self.PID:04X}' in path.upper(): return path
            index += 1
    def open(self):
        if self.writer is not None: self.available = True; self.reason = 'ready'; return True
        if not self.probe:
            self.reason = 'Hardware unavailable'
            return False
        if sys.platform != 'win32':
            self.reason = 'WinUSB is only available on Windows'
            return False
        try:
            self.setupapi = self.setupapi or ctypes.WinDLL('setupapi', use_last_error=True)
            self.winusb = self.winusb or ctypes.WinDLL('winusb', use_last_error=True)
        except (AttributeError, OSError) as exc:
            self.reason = str(exc)
            return False
        try:
            self.winusb.WinUsb_Initialize.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
            self.winusb.WinUsb_Initialize.restype = ctypes.c_bool
            self.winusb.WinUsb_ControlTransfer.argtypes = [ctypes.c_void_p, _WINUSB_SETUP_PACKET, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p]
            self.winusb.WinUsb_ControlTransfer.restype = ctypes.c_bool
            self.winusb.WinUsb_Free.argtypes = [ctypes.c_void_p]
            self.winusb.WinUsb_Free.restype = ctypes.c_bool
        except AttributeError:
            pass
        try:
            guid = (ctypes.c_byte * 16).from_buffer_copy(self.USB_DEVICE_GUID)
            try: self.setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
            except AttributeError: pass
            info = self.setupapi.SetupDiGetClassDevsW(ctypes.byref(guid), None, None, 0x12)
            if not info or info == -1:
                self.reason = 'Evnia USB interface not found'
                return False
            try:
                path = self._find_path(info)
                if not path: self.reason = 'Evnia USB interface not found'; return False
                self._device_handle = self.open_device(path); interface = ctypes.c_void_p()
                if not self._device_handle or not self.winusb.WinUsb_Initialize(self._device_handle, ctypes.byref(interface)): self.reason = 'WinUSB initialization failed'; return False
                self._handle = interface
                self.reason = 'ready'
                self.available = True
                return True
            finally: self.setupapi.SetupDiDestroyDeviceInfoList(ctypes.c_void_p(info))
        except (AttributeError, OSError, ctypes.ArgumentError) as exc: self.reason = str(exc); return False
    def _native_write(self, address, data):
        # EneEc.dll uses bmRequestType=0x40, bRequest=0x80,
        # wValue=0, wIndex=low16(register); vendor trace confirms x86
        # WINUSB_SETUP_PACKET is passed by value, not by pointer.
        setup = _WINUSB_SETUP_PACKET(0x40, 0x80, (address >> 16) & 0xFFFF, address & 0xFFFF, len(data))
        buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
        transferred = ctypes.c_ulong()
        # WinUsb_ControlTransfer takes WINUSB_SETUP_PACKET by value. A
        # pointer-shaped call can crash native code instead of failing cleanly.
        ok = bool(self.winusb.WinUsb_ControlTransfer(self._handle, setup, buffer, len(data), ctypes.byref(transferred), None))
        self._last_transfer_error = ctypes.get_last_error()
        self._write_trace.append((address, len(data), ok, transferred.value, self._last_transfer_error))
        return ok and transferred.value == len(data)

    def _initialize_direct(self):
        writes = [(0x23, b"\x04")]
        return all(self._native_write(addr, data) for addr, data in writes)

    def send(self, rgb):
        if len(rgb) != 132: raise ValueError('expected 132 bytes')
        writer = self.writer or (self._native_write if self._handle else None)
        if not writer: return False
        if self.writer is None and not self._direct_initialized and self._device_handle is not None:
            if not self._initialize_direct():
                self.reason = 'Evnia direct mode initialization failed'
                return False
            self._direct_initialized = True
        return all(writer(address, data) for address, data in split_led_payload(rgb))

    def close(self):
        if self._handle and self.winusb:
            try: self.winusb.WinUsb_Free(self._handle)
            except (AttributeError, OSError): pass
        if self._device_handle and sys.platform == 'win32':
            try: ctypes.windll.kernel32.CloseHandle(self._device_handle)
            except (AttributeError, OSError): pass
        self._handle = self._device_handle = None; self.available = self.writer is not None; self._direct_initialized = False
