import unittest
import numpy as np
import ambilight

class PeakParity(unittest.TestCase):
    def test_uint8_percentile(self):
        self.assertTrue(hasattr(ambilight, 'peak90_u8'), 'fast sampler missing')
        rng = np.random.default_rng(177)
        for n in (1, 2, 7, 11, 59, 128, 250):
            x = rng.integers(0, 256, (n, 3), dtype=np.uint8)
            np.testing.assert_allclose(ambilight.peak90_u8(x), np.percentile(x.astype(np.float32), 90, axis=0), atol=0.0005)
