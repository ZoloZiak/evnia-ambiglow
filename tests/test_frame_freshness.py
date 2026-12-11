import unittest

from ambilight import classify_capture_timestamp


class CaptureFreshness(unittest.TestCase):
    def test_first_timestamp_is_fresh(self):
        self.assertEqual(classify_capture_timestamp(None, 10.0), "fresh")

    def test_new_timestamp_is_fresh(self):
        self.assertEqual(classify_capture_timestamp(10.0, 10.01), "fresh")

    def test_same_timestamp_is_repeated(self):
        self.assertEqual(classify_capture_timestamp(10.0, 10.0), "repeated")

    def test_timestamp_regression_is_repeated(self):
        self.assertEqual(classify_capture_timestamp(10.0, 9.0), "repeated")


if __name__ == "__main__":
    unittest.main()
