import unittest
import numpy as np
from ambilight import sample_44_leds

class StudioGeometry(unittest.TestCase):
    def test_corner_changes_only_its_physical_top_zone(self):
        small = np.full((45,160,4),255,np.uint8)
        cfg = dict(auto_flux=False, sharp_edges=True)
        def sample():
            return sample_44_leds(np.repeat(np.repeat(small,32,axis=0),32,axis=1),cfg)[0]
        white = sample(); small[:3,:3,:3] = [0,0,255]; red = sample()
        self.assertEqual(np.flatnonzero(np.abs(red-white).max(axis=1)>4).tolist(),[20]); self.assertGreater(red[20,0],red[20,1]+30)
