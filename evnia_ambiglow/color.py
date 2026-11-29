"""Windows color-temperature providers with graceful fallback."""
import ctypes
import sys
from .core import IdentityColorProvider

class MagnificationProvider:
    """Use Magnification.dll's fullscreen color effect when available."""
    def __init__(self, magnification=None):
        self.dll = magnification
        self.initialized = False
        self._matrix = IdentityColorProvider().matrix()
        if sys.platform == 'win32':
            try:
                self.dll = self.dll or ctypes.WinDLL('Magnification.dll')
                self.initialized = bool(self.dll.MagInitialize())
            except (OSError, AttributeError):
                self.dll = None
    def get_matrix(self):
        if not self.initialized or self.dll is None: return self._matrix
        matrix = (ctypes.c_float * 25)()
        if self.dll.MagGetFullscreenColorEffect(ctypes.byref(matrix)):
            self._matrix = [list(matrix[i * 5:i * 5 + 3]) for i in range(3)]
        return self._matrix
    def close(self):
        if self.initialized and self.dll:
            self.dll.MagUninitialize(); self.initialized = False

class FluxProvider:
    def get_matrix(self): return IdentityColorProvider().matrix()
class WindowsColorProvider:
    def __init__(self): self.primary = MagnificationProvider(); self.fallback = FluxProvider()
    def get_matrix(self):
        for p in (self.primary, self.fallback, IdentityColorProvider()):
            try: return p.get_matrix()
            except Exception: continue
