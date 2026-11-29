"""Provider-neutral frame and foreground adapters."""
import os
import sys
class ForegroundProcess:
    def current(self):
        if sys.platform != 'win32': return ''
        return ''
class FrameCapture:
    def capture(self): raise NotImplementedError
class NullCapture(FrameCapture):
    def capture(self): return None
class VLCAdapter:
    """Optional adapter boundary; VLC is not required by the core app."""
    name = 'vlc'
    def frame(self): return None
