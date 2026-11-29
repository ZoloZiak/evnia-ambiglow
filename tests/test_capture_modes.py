import unittest
from evnia_ambiglow.adapters import DxcamCapture, UnavailableCapture
from evnia_ambiglow.core import Mode, Rule, RulesEngine
from evnia_ambiglow.runtime import AmbiglowRuntime
from evnia_ambiglow.pipeline import FrameSampler

class TestCaptureModes(unittest.TestCase):
    def test_dxcam_capture_reports_unavailable_without_dxcam(self):
        capture = DxcamCapture(importer=lambda: None)
        self.assertFalse(capture.available)
        self.assertIn('dxcam', capture.reason.lower())
        self.assertIsNone(capture.capture())

    def test_sampler_maps_gap_and_bar_to_44_leds(self):
        frame = [[(x, y, 100) for x in range(8)] for y in range(6)]
        values = FrameSampler().sample(frame)
        self.assertEqual(len(values), 44)
        self.assertLess(values[11][0], values[12][0])
        self.assertNotEqual(values[24], values[43])

    def test_sampler_accepts_bgra_and_returns_rgb_payload(self):
        frame = [[(10, 20, 30, 255) for _ in range(4)] for _ in range(4)]
        payload = FrameSampler().payload(frame)
        self.assertEqual(len(payload), 132)
        self.assertEqual(payload[:3], bytes((10, 20, 30)))

    def test_runtime_live_mode_captures_samples_and_sends(self):
        class Capture:
            available = True
            reason = ''
            def capture(self): return [[(10, 20, 30) for _ in range(4)] for _ in range(4)]
        class Transport:
            def __init__(self): self.frames = []
            def send(self, frame): self.frames.append(frame); return True
        transport = Transport()
        runtime = AmbiglowRuntime(RulesEngine([Rule(mode=Mode.DIRECT)]), transport, capture=Capture(), foreground=lambda: ('',''))
        frame = runtime.frame_for_current()
        self.assertEqual(len(frame), 132)
        self.assertEqual(transport.frames, [])
        self.assertTrue(runtime.send_current())
        self.assertEqual(len(transport.frames[-1]), 132)

    def test_runtime_reports_live_mode_unsupported_without_provider(self):
        runtime = AmbiglowRuntime(RulesEngine([Rule(mode=Mode.AMBIENT)]), object(), foreground=lambda: ('',''))
        self.assertIsNone(runtime.frame_for_current())
        self.assertIn('dxcam', runtime.last_error.lower())

if __name__ == '__main__': unittest.main()
