"""Small threaded controller shared by the GUI and headless callers."""
import threading
import time
from .core import Mode
from .adapters import ForegroundProcess

class AmbiglowRuntime:
    def __init__(self, rules, transport, foreground=None, interval=0.25, capture=None):
        self.rules = rules
        self.transport = transport
        self.capture = capture
        self.foreground = foreground or ForegroundProcess().details
        self.interval = interval
        self.running = False
        self.last_error = None
        self._thread = None
        self._stop = threading.Event()

    def _frame(self, rule):
        if rule.mode == Mode.STATIC:
            return bytes(max(0, min(255, int(c))) for c in rule.color) * 44
        if rule.mode == Mode.OFF:
            return bytes(132)
        self.last_error = getattr(self.capture, 'reason', 'Capture provider unavailable') if self.capture else 'Capture provider unavailable'
        return None

    def frame_for_current(self):
        executable, title = self.foreground()
        return self._frame(self.rules.select(executable, title))

    def _loop(self):
        while not self._stop.is_set():
            try:
                executable, title = self.foreground()
                frame = self._frame(self.rules.select(executable, title))
                if frame is not None and not self.transport.send(frame):
                    self.last_error = 'Hardware unavailable'
            except Exception as exc:
                self.last_error = str(exc)
            self._stop.wait(self.interval)

    def start(self):
        if self.running:
            return True
        if not self.transport.open():
            self.last_error = getattr(self.transport, 'reason', 'Hardware unavailable')
            return False
        self._stop.clear()
        self.running = True
        self._thread = threading.Thread(target=self._loop, name='evnia-runtime', daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._stop.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=max(1.0, self.interval * 4))
        self.running = False
        self.transport.close()

    def test_pattern(self, color=(255, 0, 0)):
        if not self.transport.open():
            self.last_error = getattr(self.transport, 'reason', 'Hardware unavailable')
            return False
        try:
            return bool(self.transport.send(bytes(color) * 44))
        finally:
            self.transport.close()
