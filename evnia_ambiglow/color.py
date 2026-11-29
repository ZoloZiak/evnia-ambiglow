"""Windows color-temperature providers with graceful fallback."""
from .core import IdentityColorProvider
class MagnificationProvider:
    def get_matrix(self):
        if __import__('sys').platform != 'win32': raise RuntimeError('Windows only')
        raise RuntimeError('Magnification API not initialized')
class FluxProvider:
    def get_matrix(self): raise RuntimeError('optional f.lux adapter unavailable')
class WindowsColorProvider:
    def __init__(self): self.primary = MagnificationProvider(); self.fallback = FluxProvider()
    def get_matrix(self):
        for p in (self.primary, self.fallback, IdentityColorProvider()):
            try: return p.get_matrix()
            except Exception: continue
