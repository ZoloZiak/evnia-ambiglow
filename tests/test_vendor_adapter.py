"""Evidence gates for the static vendor path versus the unverified live path."""
import unittest

from evnia_ambiglow.core import split_led_payload
from evnia_ambiglow.vendor_protocol import build_static_all_zones
from evnia_ambiglow.vendor_adapter import StaticVendorDryRun, UnsupportedLiveFrame


class TestVendorAdapter(unittest.TestCase):
    def test_static_plan_has_exact_vendor_register_order_and_no_device(self):
        plan = StaticVendorDryRun((108, 0, 0)).register_writes()
        self.assertEqual(plan, tuple(build_static_all_zones((108, 0, 0))))
        self.assertEqual(len(plan), 29)
        self.assertEqual(plan[-1], (0xE05F, b'\x01'))

    def test_static_plan_rejects_per_led_payload_without_touching_transport(self):
        plan = StaticVendorDryRun((108, 0, 0))
        with self.assertRaises(UnsupportedLiveFrame):
            plan.from_live_frame(bytes(range(132)))

    def test_legacy_five_chunks_do_not_overlap_vendor_static_registers(self):
        old = split_led_payload(bytes(range(132)))
        new = StaticVendorDryRun((108, 0, 0)).register_writes()
        self.assertEqual([addr for addr, _ in old], [0xE300, 0xE309, 0xE324, 0xE33F, 0xE348])
        self.assertTrue(set(addr for addr, _ in old).isdisjoint(addr for addr, _ in new))
        self.assertEqual(sum(len(data) for _, data in old), 132)
        self.assertEqual([len(data) for _, data in new if 0xE980 <= _ <= 0xE989], [3] * 4)


if __name__ == '__main__':
    unittest.main()
