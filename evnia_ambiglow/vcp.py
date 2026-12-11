"""Read-only vendor VCP command mapping for Ambiglow controls."""
from collections.abc import Callable


VCP_COMMANDS = {
    "mode": "EXT_OP_E2A0_19_AmbiglowLightMode",
    "color": "EXT_OP_E2A0_1A_AmbiglowColors",
    "position": "EXT_OP_E2A0_1B_AmbiglowLightPosition",
    "brightness": "EXT_OP_E2A0_1C_AmbiglowLightBrightness",
    "speed": "EXT_OP_E2A0_1D_AmbiglowLightSpeed",
    "direction": "EXT_OP_E2A0_1E_AmbiglowLightDirection",
}


class EvniaVcpReader:
    """Translate semantic fields to vendor read commands without writes."""

    def __init__(self, read_command: Callable[[str], int]):
        self._read_command = read_command

    def read(self, field: str) -> int:
        return self._read_command(VCP_COMMANDS[field])
