import unittest
from unittest.mock import Mock, patch
import ambilight as a

class LiveRecovery(unittest.TestCase):
    def test_capture_timestamp_distinguishes_fresh_and_repeated_frames(self):
        self.assertEqual(a.classify_capture_timestamp(None, 1.0), 'fresh')
        self.assertEqual(a.classify_capture_timestamp(1.0, 1.1), 'fresh')
        self.assertEqual(a.classify_capture_timestamp(1.1, 1.1), 'repeated')

    def test_hotplug_refreshes_cached_outputs_without_grabbing_a_frame(self):
        stale = 'Device[0] Output[0]: Res:(3840, 2160) Rot:0 Primary:True'
        attached = stale + '\nDevice[0] Output[1]: Res:(5120, 1440) Rot:0 Primary:False'
        with patch.object(a.dxcam, 'output_info', side_effect=[stale, attached]), patch.object(a.dxcam, 'create', side_effect=RuntimeError('should not open camera')), patch.object(a.dxcam, '__factory', Mock()):
            self.assertEqual(a.find_evnia_output_idx(), 1)

    def test_output_lookup_retries_after_a_dxgi_error(self):
        attached = 'Device[0] Output[1]: Res:(5120, 1440) Rot:0 Primary:False'
        with patch.object(a.dxcam, 'output_info', side_effect=[RuntimeError('stale factory'), attached]), patch.object(a.dxcam, '__factory', Mock()):
            self.assertEqual(a.find_evnia_output_idx(), 1)

    def test_capture_reset_waits_out_a_short_gap(self):
        self.assertFalse(a.should_reset_capture(0.0))
        self.assertFalse(a.should_reset_capture(7.9))
        self.assertTrue(a.should_reset_capture(8.0))
        self.assertTrue(a.should_reset_capture(30.0))
    def test_partial_usb_frame_stops_immediately(self):
        dev = object.__new__(a.EvniaWinUSB)
        dev.write_reg = Mock(side_effect=[True, False, True, True, True])
        self.assertFalse(dev.write_leds(bytes(132)))
        self.assertEqual(dev.write_reg.call_count, 2)
