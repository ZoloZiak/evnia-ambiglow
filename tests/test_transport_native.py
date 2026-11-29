import ctypes
import unittest
from unittest.mock import patch

from evnia_ambiglow.core import split_led_payload
from evnia_ambiglow.transport import EvniaWinUSBTransport


class SetupApiFake:
    def __init__(self):
        self.calls = []
    def SetupDiGetClassDevsW(self, guid, enum, parent, flags):
        self.calls.append(('get_devs', flags))
        return 7
    def SetupDiEnumDeviceInterfaces(self, info, devinfo, guid, index, data):
        self.calls.append(('enum', index))
        return index == 0
    def SetupDiGetDeviceInterfaceDetailW(self, info, data, detail, size, required, devinfo):
        self.calls.append(('detail', size, bool(detail)))
        detail = detail._obj if hasattr(detail, '_obj') else detail
        if not detail:
            required._obj.value = 64
            return False
        detail.DevicePath = 'USB#VID_0CF2&PID_B201#demo'
        return True
    def SetupDiDestroyDeviceInfoList(self, info):
        self.calls.append(('destroy', info))


class WinUsbFake:
    def __init__(self):
        self.writes = []
    def WinUsb_Initialize(self, handle, interface):
        interface._obj.value = 99
        return True
    def WinUsb_ControlTransfer(self, interface, setup, buffer, length, transferred, overlapped):
        self.writes.append((interface, bytes(setup), bytes(buffer[:length])))
        transferred._obj.value = length
        return True
    def WinUsb_Free(self, interface):
        return True


class TestNativeTransport(unittest.TestCase):
    def test_open_enumerates_path_opens_and_initializes_winusb(self):
        setupapi, winusb = SetupApiFake(), WinUsbFake()
        opened = []
        transport = EvniaWinUSBTransport(
            setupapi=setupapi, winusb=winusb,
            open_device=lambda path: opened.append(path) or 42,
        )
        with patch('evnia_ambiglow.transport.sys.platform', 'win32'):
            self.assertTrue(transport.open())
        self.assertEqual(opened, ['USB#VID_0CF2&PID_B201#demo'])
        self.assertEqual(transport._handle.value, 99)
        self.assertTrue(any(c[0] == 'detail' and c[2] for c in setupapi.calls))

    def test_send_uses_exact_five_chunks_and_known_control_setup(self):
        winusb = WinUsbFake()
        transport = EvniaWinUSBTransport(writer=None, winusb=winusb)
        transport._handle = 99
        payload = bytes(range(132))
        self.assertTrue(transport.send(payload))
        self.assertEqual([(x[1][0], x[1][1], x[1][2] | x[1][3] << 8, x[1][6] | x[1][7] << 8)
                          for x in winusb.writes],
                         [(0x40, 0x09, 0xE300, 9), (0x40, 0x09, 0xE309, 27),
                          (0x40, 0x09, 0xE324, 27), (0x40, 0x09, 0xE33F, 9),
                          (0x40, 0x09, 0xE348, 60)])

    def test_close_frees_interface_and_handle(self):
        winusb = WinUsbFake()
        transport = EvniaWinUSBTransport(winusb=winusb)
        transport._handle, transport._device_handle = 99, 42
        transport.close()
        self.assertIsNone(transport._handle)
        self.assertIsNone(transport._device_handle)


if __name__ == '__main__':
    unittest.main()
