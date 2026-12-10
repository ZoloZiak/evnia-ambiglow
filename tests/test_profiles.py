import unittest

from evnia_ambiglow.profiles import (
    PROFILE_DEFAULTS,
    apply_profile,
    profile_config,
    smoothing_steps,
)


class TestProfiles(unittest.TestCase):
    def test_named_profiles_are_foreground_independent(self):
        self.assertEqual(set(PROFILE_DEFAULTS), {"office", "film", "static"})
        self.assertEqual(profile_config("office")["mode"], "live")
        self.assertEqual(profile_config("film")["mode"], "live")
        self.assertEqual(profile_config("static")["mode"], "static")

    def test_film_and_office_enable_sharp_edges(self):
        self.assertTrue(profile_config("office")["sharp_edges"])
        self.assertTrue(profile_config("film")["sharp_edges"])
        self.assertFalse(profile_config("static")["sharp_edges"])

    def test_profile_selection_preserves_manual_settings_and_normalizes_name(self):
        cfg = {"profile": "static", "brightness": 0.42, "unrelated": "kept"}
        result = apply_profile(cfg, "FILM")
        self.assertEqual(result["profile"], "film")
        self.assertEqual(result["brightness"], 0.42)
        self.assertEqual(result["unrelated"], "kept")
        self.assertTrue(result["sharp_edges"])

    def test_smoothing_is_profile_specific(self):
        decay, attack = smoothing_steps(profile_config("film"), 30, 120)
        self.assertAlmostEqual(decay, 1.0 - 0.25 ** 0.25)
        self.assertAlmostEqual(attack, 1.0 - 0.03 ** 0.25)
        decay, attack = smoothing_steps(profile_config("office"), 30, 120)
        self.assertLess(decay, 0.04)
        self.assertLess(attack, 0.05)
        self.assertEqual(smoothing_steps(profile_config("static"), 30, 120), (0.0, 0.0))

    def test_unknown_profile_falls_back_to_static(self):
        self.assertEqual(profile_config("does-not-exist")["profile"], "static")


if __name__ == "__main__":
    unittest.main()
