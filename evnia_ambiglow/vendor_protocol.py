"""Evidence-backed vendor Ambiglow control sequence.

This is deliberately separate from the 132-byte live-frame transport. The
sequence was captured from EvniaServe's Ec_WriteRegs calls while applying the
Static Ambiglow effect to all zones.
"""
from collections.abc import Iterable


_STATIC_PREFIX = ((0x23, b"\x04"),)
_REGION_SETUP = (
    (0xE021, 1), (0xE031, 1), (0xE041, 1), (0xE051, 1),
    (0xE020, 0), (0xE030, 0), (0xE040, 0), (0xE050, 0),
    (0xE022, 0), (0xE032, 0), (0xE042, 0), (0xE052, 0),
    (0xE023, 0), (0xE033, 0), (0xE043, 0), (0xE053, 0),
    (0xE029, 4), (0xE039, 4), (0xE049, 4), (0xE059, 4),
)
_COLOR_REGISTERS = (0xE980, 0xE983, 0xE986, 0xE989)
_COMMITS = (0xE02F, 0xE03F, 0xE04F, 0xE05F)


def build_static_all_zones(color: tuple[int, int, int]) -> list[tuple[int, bytes]]:
    """Build the exact captured static/all-zones register sequence.

    This returns data only. It never opens a device or performs a write.
    """
    if len(color) != 3 or any(not isinstance(v, int) or not 0 <= v <= 255 for v in color):
        raise ValueError("color must contain three byte values")
    rgb = bytes(color)
    writes = list(_STATIC_PREFIX)
    writes.extend((register, bytes((value,))) for register, value in _REGION_SETUP)
    writes.extend((register, rgb) for register in _COLOR_REGISTERS)
    writes.extend((register, b"\x01") for register in _COMMITS)
    return writes


def apply_writes(writer, writes: Iterable[tuple[int, bytes]]) -> bool:
    """Apply a pre-built sequence through an injected writer only."""
    return all(bool(writer(register, data)) for register, data in writes)
