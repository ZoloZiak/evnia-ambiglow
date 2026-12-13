"""Standalone Evnia Ambilight Studio app.

A real desktop window (native Tk, no browser, no service), talking to the
running daemon over HTTP on 127.0.0.1:8765. Draws the 44 LED strip, shows the
live status, and writes config changes straight back to the daemon.

Run:  pythonw.exe studio_app.py
"""
import json
import os
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox
import urllib.request

API = "http://127.0.0.1:8765"
LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio_app.log")
TOTAL_LEDS = 44
STAND_START, STAND_END = 31, 36

# layout: index -> (x, y) in canvas pixels
# 0-2 right edge, 3-20 top edge, 21-23 left edge, 24-43 centre background bar
W, H = 720, 520
MX, MY, MW, MH = 190, 70, 340, 250  # monitor rectangle


def _lerp(a, b, t):
    return a + (b - a) * t


def build_layout():
    pts = {}
    # top: 3..20 (18 LEDs)
    for i in range(3, 21):
        t = (i - 3) / 17
        pts[i] = (_lerp(MX - 14, MX + MW + 14, t), MY - 16)
    # right: 0..2 (3 LEDs)
    for i in range(3):
        t = (i + 0.5) / 3
        pts[i] = (MX + MW + 16, _lerp(MY + 10, MY + MH - 10, t))
    # left: 21..23 (3 LEDs)
    for i in range(21, 24):
        t = (i - 21 + 0.5) / 3
        pts[i] = (MX - 16, _lerp(MY + 10, MY + MH - 10, t))
    # centre 24..43 (20 LEDs): rear background bar below the monitor
    for i in range(24, 44):
        t = (i - 24) / 19
        pts[i] = (_lerp(MX - 20, MX + MW + 20, t), MY + MH + 34)
    return pts


LAYOUT = build_layout()


class App:
    def __init__(self, root):
        self.root = root
        self.config = {}
        self.leds = [[0, 0, 0]] * TOTAL_LEDS
        self.running = True
        self._lock = threading.Lock()
        self._build_ui()
        self._poll()

    def _build_ui(self):
        root = self.root
        root.title("Evnia 49M2C8900 Ambilight Studio")
        root.geometry("1000x640")
        root.minsize(900, 560)

        try:
            root.iconbitmap(default="studio.ico")
        except Exception:
            pass

        # ---------- canvas: the strip ----------
        self.canvas = tk.Canvas(root, width=W, height=H, bg="#0b0b0d", highlightthickness=0)
        self.canvas.pack(side="top", fill="both", expand=True, padx=10, pady=10)

        self.shapes = {}
        # monitor outline
        self.canvas.create_rectangle(MX, MY, MX + MW, MY + MH, outline="#2a2a30", width=2)
        for i, (x, y) in sorted(LAYOUT.items()):
            r = 7 if i < 24 else 6
            oval = self.canvas.create_oval(x - r, y - r, x + r, y + r, fill="#050505", outline="")
            self.shapes[i] = oval
        # centre bar
        self.bar = self.canvas.create_rectangle(
            MX - 20, MY + MH + 20, MX + MW + 20, MY + MH + 44,
            fill="#050505", outline="#2a2a30", width=1)
        self.bar_leds = list(range(24, 44))

        # ---------- status bar ----------
        self.status = tk.Label(root, text="connecting…", anchor="w", font=("Consolas", 10))
        self.status.pack(side="bottom", fill="x", padx=12, pady=(0, 8))

        # ---------- controls ----------
        ctrl = tk.Frame(root)
        ctrl.pack(side="bottom", fill="x", padx=12, pady=(0, 10))

        tk.Label(ctrl, text="Profiles:").pack(side="left")
        for name in ("office", "film", "static"):
            tk.Button(ctrl, text=name, width=8,
                      command=lambda n=name: self.apply_profile(n)).pack(side="left", padx=2)

        tk.Label(ctrl, text="Test:").pack(side="left", padx=(16, 0))
        for label, side in (("right", "right"), ("top", "top"), ("left", "left"), ("centre", "center")):
            tk.Button(ctrl, text=label, width=7,
                      command=lambda s=side: self.test_led(s)).pack(side="left", padx=1)

        tk.Button(ctrl, text="Stop test", command=self.stop_test).pack(side="left", padx=(8, 0))

        # sliders
        sliders = tk.Frame(root)
        sliders.pack(side="bottom", fill="x", padx=12, pady=(0, 10))

        self.vars = {}

        def add_slider(row, label, key, lo, hi, step, fmt="{:.2f}"):
            r = row % 4
            c = row // 4
            frame = tk.Frame(sliders)
            frame.grid(row=r, column=c, padx=6, pady=3, sticky="ew")
            tk.Label(frame, text=label, width=14, anchor="w").pack(side="left")
            var = tk.DoubleVar(value=1.0)
            tk.Scale(frame, variable=var, from_=lo, to=hi, resolution=step,
                     orient="horizontal", length=150, showvalue=False,
                     command=lambda v, k=key: self.set_config(k, float(v))).pack(side="left")
            lbl = tk.Label(frame, text=fmt.format(float(var.get())), width=6, anchor="w")
            lbl.pack(side="left")
            self.vars[key] = (var, lbl, fmt)

        add_slider(0, "brightness", "brightness", 0.1, 1.5, 0.01)
        add_slider(1, "gamma", "gamma", 0.5, 2.8, 0.01)
        add_slider(2, "kelvin", "kelvin", 1200, 6500, 100, "{:.0f} K")
        add_slider(3, "saturation", "saturation", 0.5, 2.0, 0.01)
        add_slider(4, "black_floor", "black_floor", 0, 30, 1, "{:.0f}")
        add_slider(5, "smooth_alpha", "smooth_alpha", 0.0, 1.0, 0.01)
        add_slider(6, "target_fps", "target_fps", 15, 60, 1, "{:.0f}")

    # ---------- daemon I/O ----------
    def _get(self, path):
        with urllib.request.urlopen(API + path, timeout=2) as f:
            return json.loads(f.read())

    def _post(self, path, payload):
        req = urllib.request.Request(
            API + path, data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=3) as f:
            return json.loads(f.read())

    def _poll(self):
        if not self.running:
            return
        try:
            s = self._get("/api/state")
            st, cfg = s["state"], s["config"]
            with self._lock:
                self.leds = st.get("leds", self.leds)
                self.config = cfg
            self._draw()
            try:
                with open(LOG_PATH, "a", encoding="utf-8") as fh:
                    fh.write(f"{time.time():.0f} OK mode={st.get('mode')} "
                             f"fps={st.get('fps')} fg={st.get('fg_proc')}\n")
            except OSError:
                pass
            self.status.config(
                text=f"mode={st.get('mode')}  fps={st.get('fps')}  "
                     f"fg={str(st.get('fg_proc'))[:28]:<28}  "
                     f"capture={st.get('capture')}  "
                     f"bounds={st.get('active_bounds')}")
        except Exception as exc:
            self.status.config(text=f"daemon nedostupne: {exc}")
        self.root.after(120, self._poll)

    def _draw(self):
        for i, (x, y) in LAYOUT.items():
            if i >= 24:
                continue
            r, g, b = self.leds[i][:3] if i < len(self.leds) else (0, 0, 0)
            hexc = f"#{r:02x}{g:02x}{b:02x}"
            try:
                self.canvas.itemconfig(self.shapes[i], fill=hexc)
            except tk.TclError:
                pass
        # centre bar: blend the 20 centre LEDs
        vals = [self.leds[i][:3] for i in range(24, 44) if i < len(self.leds)]
        if vals:
            n = len(vals)
            avg = [sum(v[c] for v in vals) / n for c in range(3)]
            hexc = "#{:02x}{:02x}{:02x}".format(*[max(0, min(255, int(v))) for v in avg])
            try:
                self.canvas.itemconfig(self.bar, fill=hexc)
            except tk.TclError:
                pass

    # ---------- actions ----------
    def apply_profile(self, name):
        try:
            self._post("/api/config", {"profile": name})
            self.status.config(text=f"profile -> {name}")
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def test_led(self, side):
        try:
            self._post("/api/test_led", {"side": side, "duration": 2.5})
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def stop_test(self):
        # stop by sending a full black frame briefly, then back to live via config
        try:
            self._post("/api/test_led", {"frame": [[0, 0, 0]] * TOTAL_LEDS, "duration": 0.4})
        except Exception:
            pass

    def set_config(self, key, value):
        try:
            self._post("/api/config", {key: value})
        except Exception:
            pass
        # update the label
        if key in self.vars:
            var, lbl, fmt = self.vars[key]
            if var.get() != value:
                var.set(value)
            try:
                lbl.config(text=fmt.format(value))
            except Exception:
                pass


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
