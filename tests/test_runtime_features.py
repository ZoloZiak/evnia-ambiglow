import sys
import time
import unittest

from evnia_ambiglow.adapters import ForegroundProcess
from evnia_ambiglow.core import Mode, Rule, RulesEngine
from evnia_ambiglow.runtime import AmbiglowRuntime
from evnia_ambiglow.transport import EvniaWinUSBTransport, UnavailableTransport


class RecordingTransport:
    def __init__(self, opened=True):
        self.opened = opened
        self.frames = []
        self.closed = False

    def open(self):
        return self.opened

    def send(self, rgb):
        self.frames.append(bytes(rgb))
        return True

    def close(self):
        self.closed = True


class TestRuntimeFeatures(unittest.TestCase):
    def test_runtime_start_stop_evaluates_rule_and_sends_static_frame(self):
        transport = RecordingTransport()
        runtime = AmbiglowRuntime(
            RulesEngine([Rule('*', mode=Mode.STATIC, color=(1, 2, 3))]),
            transport,
            foreground=lambda: ('demo.exe', 'Demo'),
            interval=0.01,
        )
        self.assertTrue(runtime.start())
        time.sleep(0.04)
        runtime.stop()
        self.assertTrue(transport.frames)
        self.assertEqual(transport.frames[-1], bytes((1, 2, 3)) * 44)
        self.assertTrue(transport.closed)
        self.assertFalse(runtime.running)

    def test_foreground_non_windows_fallback_is_empty(self):
        if sys.platform != 'win32':
            self.assertEqual(ForegroundProcess().details(), ('', ''))

    def test_transport_unavailable_is_safe(self):
        transport = EvniaWinUSBTransport()
        self.assertFalse(transport.open())
        self.assertFalse(transport.send(bytes(132)))
        self.assertIsNotNone(transport.reason)
        self.assertFalse(UnavailableTransport().send(bytes(132)))

    def test_gui_free_controller_smoke_uses_test_pattern(self):
        transport = RecordingTransport()
        runtime = AmbiglowRuntime(RulesEngine([]), transport, foreground=lambda: ('', ''))
        self.assertTrue(runtime.test_pattern((255, 0, 0)))
        self.assertEqual(transport.frames[-1], bytes((255, 0, 0)) * 44)


if __name__ == '__main__':
    unittest.main()
