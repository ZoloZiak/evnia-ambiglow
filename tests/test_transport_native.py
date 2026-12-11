import ctypes
import unittest
from unittest.mock import patch

from evnia_ambiglow.core import split_led_payload
from evnia_ambiglow.transport import EvniaWinUSBTransport
from evnia_ambiglow.vcp import EvniaVcpReader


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
        self.assertEqual([(x[1][0], x[1][1], x[1][2] | x[1][3] << 8, x[1][4] | x[1][5] << 8, x[1][6] | x[1][7] << 8)
                          for x in winusb.writes],
                         [(0x40, 0x80, 0, 0xE300, 9), (0x40, 0x80, 0, 0xE309, 27),
                          (0x40, 0x80, 0, 0xE324, 27), (0x40, 0x80, 0, 0xE33F, 9),
                          (0x40, 0x80, 0, 0xE348, 60)])

    def test_vcp_reader_uses_read_only_external_command(self):
        calls = []
        reader = EvniaVcpReader(lambda command: calls.append(command) or 7)
        self.assertEqual(reader.read('brightness'), 7)
        self.assertEqual(calls, ['EXT_OP_E2A0_1C_AmbiglowLightBrightness'])

    def test_vcp_reader_rejects_unknown_or_write_operations(self):
        reader = EvniaVcpReader(lambda command: 0)
        with self.assertRaises(KeyError):
            reader.read('not-a-vcp-field')
        with self.assertRaises(AttributeError):
            reader.write('brightness', 1)

    def test_close_frees_interface_and_handle(self):
        winusb = WinUsbFake()
        transport = EvniaWinUSBTransport(winusb=winusb)
        transport._handle, transport._device_handle = 99, 42
        transport._direct_initialized = True
        transport.close()
        self.assertIsNone(transport._handle)
        self.assertIsNone(transport._device_handle)
        self.assertFalse(transport._direct_initialized)

    def test_vendor_static_sequence_matches_live_trace(self):
        from evnia_ambiglow.vendor_protocol import build_static_all_zones

        writes = build_static_all_zones((0x6C, 0x00, 0x00))
        self.assertEqual(writes[0], (0x23, b'\x04'))
        self.assertEqual(len(writes), 29)
        self.assertEqual(writes[-4:], [
            (0xE02F, b'\x01'), (0xE03F, b'\x01'),
            (0xE04F, b'\x01'), (0xE05F, b'\x01'),
        ])
        self.assertEqual(writes[21:25], [
            (0xE980, b'\x6C\x00\x00'),
            (0xE983, b'\x6C\x00\x00'),
            (0xE986, b'\x6C\x00\x00'),
            (0xE989, b'\x6C\x00\x00'),
        ])

    def test_vendor_apply_is_injected_and_stops_on_failed_write(self):
        from evnia_ambiglow.vendor_protocol import apply_writes, build_static_all_zones

        seen = []
        def writer(register, data):
            seen.append((register, data))
            return register != 0xE986

        self.assertFalse(apply_writes(writer, build_static_all_zones((1, 2, 3))))
        self.assertEqual(seen[-1], (0xE986, b'\x01\x02\x03'))
        self.assertNotIn((0xE989, b'\x01\x02\x03'), seen)


if __name__ == '__main__':
    unittest.main()
