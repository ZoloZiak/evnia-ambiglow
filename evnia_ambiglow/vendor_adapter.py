"""Dry-run-only adapter for vendor's captured static Ambiglow sequence.

The legacy E300 132-byte frame path and vendor's four E980 RGB-region writes
are separate protocols. Converting one into the other without a live-frame
trace would fabricate a mapping, so this module provides no USB send method.
"""
from dataclasses import dataclass

from .vendor_protocol import build_static_all_zones


class UnsupportedLiveFrame(ValueError):
    """No verified mapping exists from individual LEDs to vendor regions."""


@dataclass(frozen=True)
class StaticVendorDryRun:
    color: tuple[int, int, int]

    def register_writes(self) -> tuple[tuple[int, bytes], ...]:
        """Build a frozen dry-run plan; never access a device."""
        return tuple(build_static_all_zones(self.color))

    def from_live_frame(self, frame: bytes) -> None:
        """Fail closed instead of treating four regions as 44 LED zones."""
        raise UnsupportedLiveFrame(
            'No captured vendor mapping for the 132-byte live-frame path'
        )
