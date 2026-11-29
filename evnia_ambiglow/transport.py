"""Hardware-independent Ambiglow transport contracts."""
from .core import split_led_payload

class LedTransport:
    def open(self): return False
    def send(self, rgb: bytes): raise NotImplementedError
    def close(self): pass

class UnavailableTransport(LedTransport):
    def __init__(self, reason='Hardware unavailable'): self.reason = reason
    def send(self, rgb): return False

class EvniaWinUSBTransport(LedTransport):
    """WinUSB implementation seam; native calls are loaded only on Windows."""
    def __init__(self, writer=None): self.writer = writer; self.available = writer is not None
    def send(self, rgb):
        if len(rgb) != 132: raise ValueError('expected 132 bytes')
        if not self.writer: return False
        return all(self.writer(address, data) for address, data in split_led_payload(rgb))
