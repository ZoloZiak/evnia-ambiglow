import unittest
from evnia_ambiglow.adapters import DxcamCapture, UnavailableCapture
from evnia_ambiglow.core import Mode, Rule, RulesEngine
from evnia_ambiglow.runtime import AmbiglowRuntime

class TestCaptureModes(unittest.TestCase):
    def test_dxcam_capture_reports_unavailable_without_dxcam(self):
        capture = DxcamCapture(importer=lambda: None)
        self.assertFalse(capture.available)
        self.assertIn('dxcam', capture.reason.lower())
        self.assertIsNone(capture.capture())

    def test_runtime_reports_live_mode_unsupported_without_provider(self):
        runtime = AmbiglowRuntime(RulesEngine([Rule(mode=Mode.AMBIENT)]), object(), foreground=lambda: ('',''))
        self.assertIsNone(runtime.frame_for_current())
        self.assertIn('capture', runtime.last_error.lower())

if __name__ == '__main__': unittest.main()
