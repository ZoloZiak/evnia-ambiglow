import json
import unittest
from evnia_ambiglow.core import (
    Mode, Profile, Rule, RulesEngine, split_led_payload, migrate_config,
    ColorProviderChain, IdentityColorProvider,
)

class TestCore(unittest.TestCase):
    def test_profile_matches_executable_and_window(self):
        p = Profile('VLC', Rule(executable='vlc.exe', window_contains='movie'))
        self.assertTrue(p.matches('VLC.EXE', 'My Movie'))
        self.assertFalse(p.matches('VLC.EXE', 'Settings'))

    def test_rule_priority_prefers_specific_then_order(self):
        rules = [Rule('default', mode=Mode.OFF), Rule('vlc.exe', mode=Mode.VIDEO), Rule('vlc.exe', window_contains='live', mode=Mode.DIRECT)]
        engine = RulesEngine(rules)
        self.assertEqual(engine.select('vlc.exe', 'Live Stream').mode, Mode.DIRECT)
        self.assertEqual(engine.select('vlc.exe', 'Other').mode, Mode.VIDEO)

    def test_config_migration_preserves_legacy_settings_and_adds_profiles(self):
        result = migrate_config({'brightness': 0.5, 'auto_flux': True})
        self.assertEqual(result['version'], 2)
        self.assertEqual(result['settings']['brightness'], 0.5)
        self.assertEqual(result['profiles'], [])

    def test_led_payload_is_split_into_protocol_chunks(self):
        payload = bytes(range(132))
        chunks = split_led_payload(payload)
        self.assertEqual([(a, len(data)) for a, data in chunks], [(0xE300,9),(0xE309,27),(0xE324,27),(0xE33F,9),(0xE348,60)])
        self.assertEqual(b''.join(data for _, data in chunks), payload)

    def test_color_provider_falls_back_when_primary_unavailable(self):
        class Broken:
            def get_matrix(self): raise RuntimeError('not available')
        chain = ColorProviderChain([Broken(), IdentityColorProvider()])
        self.assertEqual(chain.matrix(), IdentityColorProvider().matrix())

if __name__ == '__main__': unittest.main()
