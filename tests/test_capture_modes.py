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

    def test_sampler_maps_perimeter_to_physical_front_view_positions(self):
        # Coordinates are sampled from the front-view image; numbering is physical back-view.
        width, height = 100, 100
        frame = [[(x, y, 0) for x in range(width)] for y in range(height)]
        values = FrameSampler(gap=0.10).sample(frame)
        self.assertEqual(len(values), 44)
        self.assertEqual([values[i][1] for i in range(3)], [97, 50, 3])
        self.assertGreater(values[3][0], values[11][0])
        self.assertGreater(values[11][0], values[12][0])
        self.assertGreater(values[12][0], values[20][0])
        self.assertEqual([values[i][1] for i in range(21, 24)], [3, 50, 97])

    def test_sampler_accepts_bgra_and_converts_to_rgb(self):
        frame = [[(10, 20, 30, 255) for _ in range(4)] for _ in range(4)]
        payload = FrameSampler().payload(frame)
        self.assertEqual(payload[:3], bytes((30, 20, 10)))

    def test_sampler_payload_has_44_rgb_values(self):
        frame = [[(10, 20, 30) for _ in range(4)] for _ in range(4)]
        payload = FrameSampler().payload(frame)
        self.assertEqual(len(payload), 44 * 3)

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
