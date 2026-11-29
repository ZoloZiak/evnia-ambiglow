"""Universal profile, protocol, and provider primitives."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol

class Mode(str, Enum):
    OFF = 'off'; STATIC = 'static'; DIRECT = 'direct'; VIDEO = 'video'; AMBIENT = 'ambient'

@dataclass
class Rule:
    executable: str = '*'
    window_contains: str = ''
    mode: Mode = Mode.OFF
    priority: int = 0
    color: tuple[int, int, int] = (108, 0, 0)

@dataclass
class Profile:
    name: str
    rule: Rule
    enabled: bool = True
    def matches(self, executable: str, window_title: str = '') -> bool:
        exe_ok = self.rule.executable in ('*', '') or self.rule.executable.casefold() == executable.casefold()
        title_ok = not self.rule.window_contains or self.rule.window_contains.casefold() in window_title.casefold()
        return self.enabled and exe_ok and title_ok

class RulesEngine:
    def __init__(self, rules: list[Rule | Profile]): self.rules = rules
    def select(self, executable: str, window_title: str = '') -> Rule:
        matches = [x.rule if isinstance(x, Profile) else x for x in self.rules if (x.matches(executable, window_title) if isinstance(x, Profile) else Profile('', x).matches(executable, window_title))]
        return sorted(enumerate(matches), key=lambda pair: (pair[1].priority, pair[0]), reverse=True)[0][1] if matches else Rule()

def split_led_payload(payload: bytes) -> list[tuple[int, bytes]]:
    chunks = ((0xE300, 9), (0xE309, 27), (0xE324, 27), (0xE33F, 9), (0xE348, 60))
    if len(payload) != 132: raise ValueError('Evnia payload must contain 44 RGB LEDs (132 bytes)')
    pos = 0
    out = []
    for address, size in chunks:
        out.append((address, payload[pos:pos + size])); pos += size
    return out

def migrate_config(raw: dict[str, Any]) -> dict[str, Any]:
    if raw.get('version') == 2: return raw
    legacy_keys = {'brightness','gamma','saturation','kelvin','auto_flux','target_fps','led_hz','idle_rgb'}
    settings = {k: raw[k] for k in legacy_keys if k in raw}
    return {'version': 2, 'settings': settings, 'profiles': [], 'device': {'vid': '0CF2', 'pid': 'B201', 'leds': 44}}

class ColorProvider(Protocol):
    def get_matrix(self) -> list[list[float]]: ...
class IdentityColorProvider:
    def matrix(self): return [[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]]
class ColorProviderChain:
    def __init__(self, providers): self.providers = providers
    def matrix(self):
        for provider in self.providers:
            try: return provider.get_matrix()
            except Exception: continue
        return IdentityColorProvider().matrix()
