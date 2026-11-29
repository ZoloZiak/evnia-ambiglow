"""Provider-neutral frame and foreground adapters."""
import ctypes
import sys

class ForegroundProcess:
    """Read the active Windows window and owning executable."""
    def __init__(self, user32=None, kernel32=None):
        self.user32 = user32
        self.kernel32 = kernel32
        if sys.platform == 'win32' and user32 is None:
            self.user32 = ctypes.windll.user32
            self.kernel32 = ctypes.windll.kernel32

    def details(self):
        if sys.platform != 'win32' or self.user32 is None:
            return '', ''
        hwnd = self.user32.GetForegroundWindow()
        if not hwnd:
            return '', ''
        title = ctypes.create_unicode_buffer(512)
        self.user32.GetWindowTextW(hwnd, title, len(title))
        pid = ctypes.c_ulong()
        self.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return '', title.value
        process = self.kernel32.OpenProcess(0x1000, False, pid.value)
        if not process:
            return '', title.value
        try:
            path = ctypes.create_unicode_buffer(1024)
            size = ctypes.c_ulong(len(path))
            if self.kernel32.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size)):
                return path.value.rsplit('\\\\', 1)[-1], title.value
            return '', title.value
        finally:
            self.kernel32.CloseHandle(process)

    def current(self):
        return self.details()[0]

class FrameCapture:
    def capture(self): raise NotImplementedError
class NullCapture(FrameCapture):
    reason = 'Capture provider unavailable'
    available = False
    def capture(self): return None

class UnavailableCapture(NullCapture):
    pass

class DxcamCapture(FrameCapture):
    """Optional Windows desktop capture through dxcam; never a hard dependency."""
    def __init__(self, importer=None):
        self._camera = None; self.reason = 'dxcam is not installed'; self.available = False
        try:
            module = (importer or __import__)('dxcam')
            self._camera = module.create(output_color='RGB'); self.available = True; self.reason = ''
        except Exception as exc:
            self.reason = 'dxcam unavailable: ' + str(exc)

    def capture(self):
        if not self._camera: return None
        try: return self._camera.grab()
        except Exception as exc: self.reason = 'dxcam unavailable: ' + str(exc); return None

class VLCAdapter:
    """Optional adapter boundary; VLC is not required by the core app."""
    name = 'vlc'
    def frame(self): return None
