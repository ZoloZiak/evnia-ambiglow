import unittest

import numpy as np

from edge_sampler import sample_edge_zones


class EdgeSamplerTests(unittest.TestCase):
    def test_isolated_top_patch_lights_only_its_zone(self):
        frame = np.full((120, 240, 3), 255, dtype=np.uint8)
        frame[:18, 100:120] = (20, 40, 220)  # BGR red detail

        leds = sample_edge_zones(frame, depth=0.22, peak_weight=0.35)

        self.assertGreater(leds[10, 0], 150)  # RGB red, top zone near x=110
        self.assertGreater(leds[10, 1], 20)
        self.assertGreater(leds[9, 0], 150)
        self.assertGreater(leds[11, 0], 150)
        self.assertTrue(np.all(leds[21:, 1] > 150))

    def test_uniform_white_stays_white_on_all_edges(self):
        frame = np.full((120, 240, 3), 255, dtype=np.uint8)

        leds = sample_edge_zones(frame, depth=0.22, peak_weight=0.35)

        np.testing.assert_allclose(leds, 255, atol=1)

    def test_side_and_top_details_do_not_cross_at_corner(self):
        frame = np.full((120, 240, 3), 255, dtype=np.uint8)
        frame[:18, :24] = (220, 30, 30)  # BGR blue, top-left corner
        frame[44:76, :18] = (30, 220, 30)  # BGR green, left side

        leds = sample_edge_zones(frame, depth=0.22, peak_weight=0.35)

        # Top-left corner belongs to the first top zone, not every adjacent zone.
        self.assertGreater(leds[3, 2], 150)
        self.assertGreater(leds[22, 1], 150)
        self.assertLess(leds[3, 1], 100)
        self.assertLess(leds[22, 2], 100)


if __name__ == "__main__":
    unittest.main()
