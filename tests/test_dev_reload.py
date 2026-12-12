import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.dev_reload import reload_source, watch


class ReloadSourceTests(unittest.TestCase):
    def test_invalid_edit_preserves_daemon_until_next_valid_save(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'ambilight.py'
            restarts = []
            source.write_text('def broken(', encoding='utf-8')
            self.assertFalse(reload_source(root, lambda: restarts.append('restart')))
            self.assertEqual(restarts, [])
            source.write_text('pass\n', encoding='utf-8')
            self.assertTrue(reload_source(root, lambda: restarts.append('restart')))
            self.assertEqual(restarts, ['restart'])


class DevReloadTests(unittest.TestCase):
    def test_save_burst_restarts_once_after_quiet_period(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'ambilight.py'
            source.write_text('a', encoding='utf-8')
            restarts = []

            def ticks():
                yield 0
                source.write_text('ab', encoding='utf-8')
                yield 1
                source.write_text('abc', encoding='utf-8')
                yield 2
                (root / 'config.json').write_text('{}', encoding='utf-8')
                yield 3
                self.assertEqual(restarts, [])
                yield 3.5
                self.assertEqual(restarts, ['restart'])
                yield 8

            watch(root, ticks(), lambda: restarts.append('restart'))
            self.assertEqual(restarts, ['restart'])
