"""Evnia Ambilight Studio - standalone desktop app (no browser).

One column, everything stacked vertically: preview, the 44-zone strip, then
the controls. Default is a narrow tall bar pinned to the monitor edge; a
button widens it into a large window (still one column - never side-by-side
panels). Talks to the daemon on 127.0.0.1:8765.
"""
import base64
import ctypes
import io
import json
import os
import threading
import time
import tkinter as tk
import urllib.request

from PIL import Image, ImageTk

API = "http://127.0.0.1:8765"
TOTAL_LEDS = 44
LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio_app.log")

BAR_W = 240
WIDE_W, WIDE_H = 1000, 820
WIDE_POS = (140, 70)
BAR_MARGIN = 20

ROW_H = 16
STRIP_W = 240


def hexc(rgb):
    r, g, b = (max(0, min(255, int(v))) for v in rgb[:3])
    return f"#{r:02x}{g:02x}{b:02x}"


class ScrollFrame:
    """Vertical scroll container so 12 sliders fit in a narrow window."""

    def __init__(self, parent):
        self.canvas = tk.Canvas(parent, bg="#0b0b0d", highlightthickness=0, width=224, height=400)
        self.scroll = tk.Scrollbar(parent, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg="#0b0b0d")
        self.win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>",
                        lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",
                         lambda e: self.canvas.itemconfig(self.win, width=e.width))

    def wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), "units")


class App:
    def __init__(self, root):
        self.root = root
        self.leds = [[0, 0, 0]] * TOTAL_LEDS
        self.config = {}
        self.preview_img = None
        self.wide = False
        self.running = True
        self._last_b64 = None
        self._lock = threading.Lock()
        self._build_ui()
        # The WM overrides geometry set before it has settled; apply the size
        # once late, size-only, and never over a window the user already resized.
        self._w_at_2s = None
        self.root.after(2000, self._snapshot_size)
        self.root.after(2600, self._apply_default_size)
        self.root.after(150, self._poll)

    # ---------- layout ----------
    def _build_ui(self):
        r = self.root
        r.title("Evnia 49M2C8900 Ambilight Studio")
        r.minsize(220, 420)
        try:
            r.iconbitmap(default="studio.ico")
        except Exception:
            pass

        self.col = tk.Frame(r, bg="#0b0b0d")
        self.col.pack(fill="both", expand=True)

        tk.Label(self.col, text="Evnia Ambilight", bg="#0b0b0d", fg="#dddddd",
                 font=("Segoe UI", 11, "bold")).pack(pady=(8, 2))

        self.preview = tk.Label(self.col, bg="#0b0b0d", text="live náhľad…",
                               fg="#666", font=("Consolas", 10))
        self.preview.pack(fill="x", padx=8)

        tk.Label(self.col, text="zóny – klik = test farba", bg="#0b0b0d",
                 fg="#888", font=("Consolas", 9)).pack(pady=(8, 2))

        self.strip = tk.Canvas(self.col, width=STRIP_W, height=ROW_H * TOTAL_LEDS + 10,
                              bg="#0b0b0d", highlightthickness=0)
        self.strip.pack(pady=(0, 6))
        self.shapes = {}
        for i in range(TOTAL_LEDS):
            y = 5 + i * ROW_H
            self.shapes[i] = self.strip.create_rectangle(
                20, y, STRIP_W - 20, y + ROW_H - 3, fill="#050505", outline="",
                tags=("zone", str(i)))
            self.strip.create_text(30, y + ROW_H / 2, text=str(i), fill="#777",
                                   font=("Consolas", 7))
        self.strip.tag_bind("zone", "<Button-1>", self._on_zone_click)

        self.status = tk.Label(self.col, text="connecting…", anchor="w",
                              font=("Consolas", 8), fg="#9a9a9a", justify="left",
                              wraplength=BAR_W - 24)
        self.status.pack(fill="x", padx=8, pady=(0, 6))

        self.scroll = ScrollFrame(self.col)
        self.scroll.canvas.bind("<MouseWheel>", self.scroll.wheel)
        self.inner = self.scroll.inner

        tk.Label(self.inner, text="Profily", anchor="w", bg="#0b0b0d",
                 fg="#aaa").pack(fill="x", pady=(6, 2))
        row = tk.Frame(self.inner, bg="#0b0b0d")
        row.pack(fill="x")
        for name in ("office", "film", "static"):
            tk.Button(row, text=name, command=lambda n=name: self.apply_profile(n)).pack(
                side="left", padx=(0, 4))

        tk.Label(self.inner, text="Režim", anchor="w", bg="#0b0b0d",
                 fg="#aaa").pack(fill="x", pady=(8, 2))
        row = tk.Frame(self.inner, bg="#0b0b0d")
        row.pack(fill="x")
        tk.Button(row, text="Live", command=lambda: self.set_mode("live")).pack(side="left", padx=(0, 4))
        tk.Button(row, text="Static", command=lambda: self.set_mode("static")).pack(side="left")

        tk.Label(self.inner, text="Test", anchor="w", bg="#0b0b0d",
                 fg="#aaa").pack(fill="x", pady=(8, 2))
        row = tk.Frame(self.inner, bg="#0b0b0d")
        row.pack(fill="x")
        for label, side in (("right", "right"), ("top", "top"),
                           ("left", "left"), ("centre", "center")):
            tk.Button(row, text=label, width=7,
                      command=lambda s=side: self.test_led(s)).pack(side="left", padx=(0, 3))
        tk.Button(row, text="Stop", command=self.stop_test).pack(side="left", padx=(6, 0))

        tk.Label(self.inner, text="Nastavenie", anchor="w", bg="#0b0b0d",
                 fg="#aaa").pack(fill="x", pady=(10, 2))
        self.vars = {}
        self._add_slider(self.inner, 0, "brightness", "brightness", 0.1, 1.5, 0.01, "{:.2f}")
        self._add_slider(self.inner, 1, "gamma", "gamma", 0.5, 2.8, 0.01, "{:.2f}")
        self._add_slider(self.inner, 2, "kelvin", "kelvin", 1200, 6500, 100, "{:.0f} K")
        self._add_slider(self.inner, 3, "saturation", "saturation", 0.5, 2.0, 0.01, "{:.2f}")
        self._add_slider(self.inner, 4, "black_floor", "black_floor", 0, 30, 1, "{:.0f}")
        self._add_slider(self.inner, 5, "smooth_alpha", "smooth_alpha", 0.0, 1.0, 0.01, "{:.2f}")
        self._add_slider(self.inner, 6, "attack_alpha", "attack_alpha", 0.0, 1.0, 0.01, "{:.2f}")
        self._add_slider(self.inner, 7, "peak_weight", "peak_weight", 0.0, 1.0, 0.01, "{:.2f}")
        self._add_slider(self.inner, 8, "center_width", "center_width", 0.2, 1.0, 0.01, "{:.2f}")
        self._add_slider(self.inner, 9, "stand_dim", "stand_dim", 0.0, 1.0, 0.01, "{:.2f}")
        self._add_slider(self.inner, 10, "target_fps", "target_fps", 15, 60, 1, "{:.0f}")
        self._add_slider(self.inner, 11, "led_hz", "led_hz", 20, 240, 1, "{:.0f}")

        bar = tk.Frame(self.col, bg="#0b0b0d")
        bar.pack(fill="x", padx=8, pady=(0, 8))
        self.toggle_btn = tk.Button(bar, text="◧ Veľké okno", command=self.toggle_wide)
        self.toggle_btn.pack(fill="x")
        tk.Button(bar, text="Zavrieť", command=r.destroy).pack(fill="x", pady=(4, 0))

    def _add_slider(self, parent, row, label, key, lo, hi, step, fmt):
        frame = tk.Frame(self.inner, bg="#0b0b0d")
        frame.pack(fill="x", pady=2)
        tk.Label(frame, text=label, width=12, anchor="w", bg="#0b0b0d",
                 fg="#bbb").pack(side="left")
        var = tk.DoubleVar(value=1.0)
        tk.Scale(frame, variable=var, from_=lo, to=hi, resolution=step,
                 orient="horizontal", length=110, showvalue=False, bg="#0b0b0d",
                 fg="#ddd", highlightthickness=0, troughcolor="#222",
                 command=lambda v, k=key: self.set_config(k, float(v))).pack(side="left")
        lbl = tk.Label(frame, text=fmt.format(float(var.get())), width=6, anchor="w",
                       bg="#0b0b0d", fg="#aaa")
        lbl.pack(side="left")
        self.vars[key] = (var, lbl, fmt)

    # ---------- geometry ----------
    def _apply_geometry(self):
        """Set size only, never position. The user owns where the window sits
        and how big it is; forcing +x+y is what made it stick to the edge."""
        r = self.root
        if self.wide:
            r.geometry(f"{WIDE_W}x{WIDE_H}")
            r.minsize(720, 560)
        else:
            sh_ = r.winfo_screenheight()
            r.geometry(f"{BAR_W}x{max(420, sh_ - 120)}")
            r.minsize(220, 420)

    def _snapshot_size(self):
        self._w_at_2s = self.root.winfo_width()

    def _apply_default_size(self):
        """Apply the default narrow size once, late, and only if the window
        hasn't been reshaped in the last fraction of a second. Position is
        never touched, so the window stays movable."""
        if self._w_at_2s is not None and abs(self.root.winfo_width() - self._w_at_2s) > 2:
            return
        self._apply_geometry()

    def toggle_wide(self):
        self.wide = not self.wide
        self._apply_geometry()
        self.toggle_btn.config(text="◧ Veľké okno" if not self.wide else "◤ Pás")
        self._maybe_resize_preview()

    def _maybe_resize_preview(self):
        # thumbnail target depends on mode; the poll handles the rest
        pass

    # ---------- daemon ----------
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
            self._maybe_preview(st.get("preview_jpg_b64"))
            self.status.config(
                text=(f"mode={st.get('mode')}  fps={st.get('fps')}  {st.get('health') or ''}\n"
                      f"fg={str(st.get('fg_proc'))[:30]}\n"
                      f"bounds={st.get('active_bounds')}\n"
                      f"profile={cfg.get('profile')}  kelvin={cfg.get('kelvin')}"))
            try:
                with open(LOG_PATH, "a", encoding="utf-8") as fh:
                    fh.write(f"{time.time():.0f} OK mode={st.get('mode')} "
                             f"fps={st.get('fps')} fg={st.get('fg_proc')}\n")
            except OSError:
                pass
        except Exception as exc:
            self.status.config(text=f"daemon nedostupne: {exc}")
        self.root.after(150, self._poll)

    def _maybe_preview(self, b64):
        if not b64 or b64 == self._last_b64:
            return
        self._last_b64 = b64
        try:
            img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
            limit = 900 if self.wide else 220
            img.thumbnail((limit, max(60, limit // 3)))
            self.preview_img = ImageTk.PhotoImage(img)
            self.preview.configure(image=self.preview_img, text="")
            try:
                with open(LOG_PATH, "a", encoding="utf-8") as fh:
                    fh.write(f"{time.time():.0f} PREVIEW {img.size[0]}x{img.size[1]}\n")
            except OSError:
                pass
        except Exception:
            pass

    def _draw(self):
        for i in range(TOTAL_LEDS):
            item = self.shapes.get(i)
            if item is None or i >= len(self.leds):
                continue
            try:
                self.strip.itemconfig(item, fill=hexc(self.leds[i]))
            except tk.TclError:
                pass

    # ---------- actions ----------
    def apply_profile(self, name):
        try:
            self._post("/api/config", {"profile": name})
        except Exception as exc:
            self.status.config(text=f"chyba: {exc}")

    def set_mode(self, mode):
        try:
            self._post("/api/config", {"mode": mode, "force_live": mode == "live"})
        except Exception as exc:
            self.status.config(text=f"chyba: {exc}")

    def test_led(self, side):
        try:
            self._post("/api/test_led", {"side": side, "duration": 2.5})
        except Exception as exc:
            self.status.config(text=f"chyba: {exc}")

    def stop_test(self):
        try:
            self._post("/api/test_led",
                       {"frame": [[0, 0, 0]] * TOTAL_LEDS, "duration": 0.4})
        except Exception:
            pass

    def _on_zone_click(self, event):
        for item in self.strip.find_withtag("zone"):
            if self.strip.find_closest(event.x, event.y)[0] == item:
                try:
                    idx = int(self.strip.gettags(item)[-1])
                except ValueError:
                    return
                try:
                    self._post("/api/test_led", {"index": idx, "duration": 2.0})
                except Exception:
                    pass
                return


def _single_instance():
    """Named mutex: a second copy exits instead of stacking a second window."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    handle = k32.CreateMutexW(None, False, "Local\\EvniaAmbilightStudio")
    if not handle:
        return None
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        return False
    return handle


def main():
    if _single_instance() is False:
        return 0
    root = tk.Tk()
    App(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    main()
