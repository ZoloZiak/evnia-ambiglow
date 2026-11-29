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

class EvniaWinUSBTransport(LedTransport):
    VID, PID = 0x0CF2, 0xB201
    USB_DEVICE_GUID = bytes.fromhex('a5dcf10b2f65d211901f00c04fb951ed')
    def __init__(self, writer=None, setupapi=None, winusb=None, open_device=None):
        self.writer, self.setupapi, self.winusb = writer, setupapi, winusb
        self.open_device = open_device or self._create_file
        self.available = writer is not None; self.reason = 'Hardware unavailable'
        self._handle = self._device_handle = None
    def _create_file(self, path): return ctypes.windll.kernel32.CreateFileW(path, 0xC0000000, 3, None, 3, 0x80, None)
    def _find_path(self, info):
        guid = (ctypes.c_byte * 16).from_buffer_copy(self.USB_DEVICE_GUID); index = 0
        while True:
            data = _SP_DEVICE_INTERFACE_DATA(); data.cbSize = ctypes.sizeof(data)
            if not self.setupapi.SetupDiEnumDeviceInterfaces(info, None, ctypes.byref(guid), index, ctypes.byref(data)): return None
            required = ctypes.c_uint32(); self.setupapi.SetupDiGetDeviceInterfaceDetailW(info, ctypes.byref(data), None, 0, ctypes.byref(required), None)
            class Detail(ctypes.Structure): _fields_ = [('cbSize', ctypes.c_uint32), ('DevicePath', ctypes.c_wchar * max(1, required.value))]
            blob = Detail(); blob.cbSize = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if self.setupapi.SetupDiGetDeviceInterfaceDetailW(info, ctypes.byref(data), ctypes.byref(blob), required.value, ctypes.byref(required), None):
                path = blob.DevicePath
                if f'VID_{self.VID:04X}' in path.upper() and f'PID_{self.PID:04X}' in path.upper(): return path
            index += 1
    def open(self):
        if self.writer is not None: self.available = True; return True
        if sys.platform != 'win32': self.reason = 'WinUSB is only available on Windows'; return False
        try:
            self.setupapi = self.setupapi or ctypes.WinDLL('setupapi'); self.winusb = self.winusb or ctypes.WinDLL('winusb')
            guid = (ctypes.c_byte * 16).from_buffer_copy(self.USB_DEVICE_GUID)
            try: self.setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
            except AttributeError: pass
            info = self.setupapi.SetupDiGetClassDevsW(ctypes.byref(guid), None, None, 0x12)
            if not info or info == ctypes.c_void_p(-1).value: self.reason = 'Evnia USB interface not found'; return False
            try:
                path = self._find_path(info)
                if not path: self.reason = 'Evnia USB interface not found'; return False
                self._device_handle = self.open_device(path); interface = ctypes.c_void_p()
                if not self._device_handle or not self.winusb.WinUsb_Initialize(self._device_handle, ctypes.byref(interface)): self.reason = 'WinUSB initialization failed'; return False
                self._handle = interface; self.available = True; return True
            finally: self.setupapi.SetupDiDestroyDeviceInfoList(ctypes.c_void_p(info))
        except (AttributeError, OSError, ctypes.ArgumentError) as exc: self.reason = str(exc); return False
    def _native_write(self, address, data):
        setup = (ctypes.c_ubyte * 8)(0x40, 0x09, address & 255, address >> 8, 0, 0, len(data) & 255, len(data) >> 8); buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data); transferred = ctypes.c_ulong()
        return bool(self.winusb.WinUsb_ControlTransfer(self._handle, setup, buffer, len(data), ctypes.byref(transferred), None)) and transferred.value == len(data)
    def send(self, rgb):
        if len(rgb) != 132: raise ValueError('expected 132 bytes')
        writer = self.writer or (self._native_write if self._handle else None); return bool(writer) and all(writer(address, data) for address, data in split_led_payload(rgb))
    def close(self):
        if self._handle and self.winusb:
            try: self.winusb.WinUsb_Free(self._handle)
            except (AttributeError, OSError): pass
        if self._device_handle and sys.platform == 'win32':
            try: ctypes.windll.kernel32.CloseHandle(self._device_handle)
            except (AttributeError, OSError): pass
        self._handle = self._device_handle = None; self.available = self.writer is not None
