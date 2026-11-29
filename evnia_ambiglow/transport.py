"""Hardware-independent Ambiglow transport contracts."""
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

class EvniaWinUSBTransport(LedTransport):
    """Best-effort WinUSB transport, with safe no-device fallback."""
    VID, PID = 0x0CF2, 0xB201
    def __init__(self, writer=None, setupapi=None, winusb=None):
        self.writer, self.setupapi, self.winusb = writer, setupapi, winusb
        self.available = writer is not None
        self.reason = 'Hardware unavailable'
        self._handle = None
    def open(self):
        if self.writer is not None:
            self.available = True
            return True
        if sys.platform != 'win32':
            self.reason = 'WinUSB is only available on Windows'
            return False
        try:
            self.setupapi = self.setupapi or ctypes.WinDLL('setupapi')
            self.winusb = self.winusb or ctypes.WinDLL('winusb')
        except OSError as exc:
            self.reason = str(exc)
            return False
        try:
            # GUID_DEVINTERFACE_USB_DEVICE; SetupDi is used instead of third-party USB packages.
            guid = ctypes.c_byte * 16
            interface_guid = guid.from_buffer_copy(bytes.fromhex('f10bdca5 2f65 d211 901f 00c04fb951ed'.replace(' ', '')))
            self.setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
            info = self.setupapi.SetupDiGetClassDevsW(ctypes.byref(interface_guid), None, None, 0x12)
            if not info or info == ctypes.c_void_p(-1).value:
                self.reason = 'Evnia USB interface not found'
                return False
            self.reason = 'Evnia USB interface requires WinUSB binding'
            try:
                self.setupapi.SetupDiDestroyDeviceInfoList(ctypes.c_void_p(info))
            except (AttributeError, ctypes.ArgumentError, OverflowError):
                pass
        except (AttributeError, OSError):
            self.reason = 'WinUSB device enumeration unavailable'
        return False
    def _native_write(self, address, data):
        # The monitor accepts vendor OUT control transfers; keep this boundary injectable.
        setup = (ctypes.c_ubyte * 8)(0x40, 0x09, address & 255, address >> 8, 0, 0, len(data), 0)
        buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
        transferred = ctypes.c_ulong()
        return bool(self.winusb.WinUsb_ControlTransfer(self._handle, setup, buffer, len(data), ctypes.byref(transferred), None)) and transferred.value == len(data)
    def send(self, rgb):
        if len(rgb) != 132: raise ValueError('expected 132 bytes')
        writer = self.writer or (self._native_write if self._handle else None)
        if not writer: return False
        return all(writer(address, data) for address, data in split_led_payload(rgb))
    def close(self): self._handle = None
