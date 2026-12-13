"""Evnia Ambilight Studio - standalone desktop app (no browser).

Native Tk window talking to the daemon on 127.0.0.1:8765. Everything the old
web studio had: live preview, all 44 zones clickable, every config knob,
profiles, per-side tests, and a "bar" mode that shrinks the window into a tall
narrow strip pinned to the side of the monitor.
"""
import base64
import io
import json
import os
import time
import tkinter as tk
import urllib.request

from PIL import Image, ImageTk

API = "http://127.0.0.1:8765"
TOTAL_LEDS = 44
LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio_app.log")

W, H = 1180, 760
MX, MY, MW, MH = 200, 80, 380, 280  # monitor rectangle (physical layout)
BAR_W = 190

PROFILES = ("office", "film", "static")


def _lerp(a, b, t):
    return a + (b - a) * t


def build_layout():
    """index -> (x, y) for the 24 perimeter LEDs (0-23)."""
    pts = {}
    for i in range(3, 21):            # top: 3..20
        t = (i - 3) / 17
        pts[i] = (_lerp(MX - 16, MX + MW + 16, t), MY - 18)
    for i in range(3):                # right: 0..2
        pts[i] = (MX + MW + 18, _lerp(MY + 12, MY + MH - 12, (i + 0.5) / 3))
    for i in range(21, 24):           # left: 21..23
        pts[i] = (MX - 18, _lerp(MY + 12, MY + MH - 12, (i - 21 + 0.5) / 3))
    return pts


PERIM = build_layout()
CENTER = list(range(24, 44))         # rear background bar, 20 LEDs


def hexc(rgb):
    r, g, b = (max(0, min(255, int(v))) for v in rgb[:3])
    return f"#{r:02x}{g:02x}{b:02x}"


class App:
    def __init__(self, root):
        self.root = root
        self.leds = [[0, 0, 0]] * TOTAL_LEDS
        self.config = {}
        self.preview_img = None
        self.bar = False
        self.running = True
        self._lock = __import__("threading").Lock()
        self._last_b64 = None
        self._build_ui()
        self.root.after(120, self._poll)

    # ---------- UI ----------
    def _build_ui(self):
        r = self.root
        r.title("Evnia 49M2C8900 Ambilight Studio")
        r.geometry(f"{W}x{H}+120+60")
        r.minsize(760, 520)
        try:
            r.iconbitmap(default="studio.ico")
        except Exception:
            pass

        wrap = tk.Frame(r)
        wrap.pack(fill="both", expand=True)
        self.wrap = wrap

        # --- left: live preview ---
        left = tk.Frame(wrap)
        left.pack(side="left", fill="both", expand=True, padx=(10, 6), pady=10)
        self.preview = tk.Label(left, bg="#0b0b0d", text="live náhľad…",
                                fg="#666", font=("Consolas", 11))
        self.preview.pack(fill="both", expand=True)
        tk.Label(left, text="live capture (z daemonu)",
                 fg="#888", anchor="w").pack(fill="x", pady=(4, 0))

        # --- centre: the strip ---
        centre = tk.Frame(wrap)
        centre.pack(side="left", fill="both", expand=False, padx=6, pady=10)
        self.canvas = tk.Canvas(centre, width=620, height=560, bg="#0b0b0d",
                                highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.shapes = {}
        self.canvas.create_rectangle(MX, MY, MX + MW, MY + MH, outline="#2a2a30", width=2)
        for i, (x, y) in sorted(PERIM.items()):
            rr = 9
            self.shapes[i] = self.canvas.create_oval(
                x - rr, y - rr, x + rr, y + rr, fill="#050505", outline="",
                tags=("zone", str(i)))
        for i in CENTER:  # centre bar behind monitor edge
            x = _lerp(MX - 24, MX + MW + 24, (i - 24) / 19)
            self.canvas.create_rectangle(x - 8, MY + MH + 30, x + 8, MY + MH + 52,
                                         fill="#050505", outline="", tags=("zone", str(i)))
        self.canvas.tag_bind("zone", "<Button-1>", self._on_zone_click)
        tk.Label(centre, text="klik na zónu = test farba", fg="#888").pack(pady=4)

        # --- right: controls ---
        right = tk.Frame(wrap, width=380)
        right.pack(side="left", fill="y", padx=(6, 10), pady=10)
        right.pack_propagate(False)

        self.status = tk.Label(right, text="connecting…", anchor="w",
                               font=("Consolas", 9), justify="left", wraplength=360)
        self.status.pack(fill="x")

        tk.Label(right, text="Profily", anchor="w").pack(fill="x", pady=(10, 2))
        prof_row = tk.Frame(right)
        prof_row.pack(fill="x")
        for name in PROFILES:
            tk.Button(prof_row, text=name, command=lambda n=name: self.apply_profile(n)).pack(
                side="left", padx=(0, 4))

        tk.Label(right, text="Test", anchor="w").pack(fill="x", pady=(10, 2))
        trow = tk.Frame(right)
        trow.pack(fill="x")
        for label, side in (("right", "right"), ("top", "top"),
                           ("left", "left"), ("centre", "center")):
            tk.Button(trow, text=label, width=8,
                      command=lambda s=side: self.test_led(s)).pack(side="left", padx=(0, 4))
        tk.Button(trow, text="Stop", command=self.stop_test).pack(side="left", padx=(8, 0))

        tk.Label(right, text="Režim", anchor="w").pack(fill="x", pady=(10, 2))
        mrow = tk.Frame(right)
        mrow.pack(fill="x")
        tk.Button(mrow, text="Live", command=lambda: self.set_mode("live")).pack(side="left", padx=(0, 4))
        tk.Button(mrow, text="Static", command=lambda: self.set_mode("static")).pack(side="left")

        tk.Label(right, text="Nastavenie", anchor="w").pack(fill="x", pady=(10, 2))
        self.vars = {}
        self._add_slider(right, 0, "brightness", "brightness", 0.1, 1.5, 0.01, "{:.2f}")
        self._add_slider(right, 1, "gamma", "gamma", 0.5, 2.8, 0.01, "{:.2f}")
        self._add_slider(right, 2, "kelvin", "kelvin", 1200, 6500, 100, "{:.0f} K")
        self._add_slider(right, 3, "saturation", "saturation", 0.5, 2.0, 0.01, "{:.2f}")
        self._add_slider(right, 4, "black_floor", "black_floor", 0, 30, 1, "{:.0f}")
        self._add_slider(right, 5, "smooth_alpha", "smooth_alpha", 0.0, 1.0, 0.01, "{:.2f}")
        self._add_slider(right, 6, "attack_alpha", "attack_alpha", 0.0, 1.0, 0.01, "{:.2f}")
        self._add_slider(right, 7, "peak_weight", "peak_weight", 0.0, 1.0, 0.01, "{:.2f}")
        self._add_slider(right, 8, "center_width", "center_width", 0.2, 1.0, 0.01, "{:.2f}")
        self._add_slider(right, 9, "stand_dim", "stand_dim", 0.0, 1.0, 0.01, "{:.2f}")
        self._add_slider(right, 10, "target_fps", "target_fps", 15, 60, 1, "{:.0f}")
        self._add_slider(right, 11, "led_hz", "led_hz", 20, 240, 1, "{:.0f}")

        bar = tk.Frame(right)
        bar.pack(fill="x", pady=(12, 0))
        tk.Button(bar, text="⤭ Pásový režim", command=self.toggle_bar).pack(fill="x")
        tk.Button(bar, text="Zavrieť", command=r.destroy).pack(fill="x", pady=(4, 0))

        # --- bar mode: a tall narrow column of the 44 LEDs ---
        self.bar_frame = tk.Frame(r, bg="#0b0b0d")
        self.bar_frame.pack_propagate(False)
        self.bar_canvas = tk.Canvas(self.bar_frame, width=BAR_W, height=700,
                                   bg="#0b0b0d", highlightthickness=0)
        self.bar_canvas.pack(fill="both", expand=True, padx=6, pady=6)
        self.bar_shapes = {}
        bh = 640 / TOTAL_LEDS
        for i in range(TOTAL_LEDS):
            y = 10 + i * bh
            self.bar_shapes[i] = self.bar_canvas.create_rectangle(
                10, y, BAR_W - 10, y + bh - 4, fill="#050505", outline="",
                tags=("bzone", str(i)))
        self.bar_canvas.tag_bind("bzone", "<Button-1>", self._on_bar_click)
        tk.Button(self.bar_frame, text="⤴", width=3,
                  command=self.toggle_bar).pack(pady=(0, 6))

    def _add_slider(self, parent, row, label, key, lo, hi, step, fmt):
        frame = tk.Frame(parent)
        frame.pack(fill="x", pady=2)
        tk.Label(frame, text=label, width=15, anchor="w").pack(side="left")
        var = tk.DoubleVar(value=1.0)
        tk.Scale(frame, variable=var, from_=lo, to=hi, resolution=step,
                 orient="horizontal", length=190, showvalue=False,
                 command=lambda v, k=key: self.set_config(k, float(v))).pack(side="left")
        lbl = tk.Label(frame, text=fmt.format(float(var.get())), width=7, anchor="w")
        lbl.pack(side="left")
        self.vars[key] = (var, lbl, fmt)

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
                text=(f"mode={st.get('mode')}  fps={st.get('fps')}\n"
                      f"fg={str(st.get('fg_proc'))[:34]}\n"
                      f"capture={st.get('capture')}\n"
                      f"bounds={st.get('active_bounds')}\n"
                      f"kelvin_cfg={cfg.get('kelvin')}  profile={cfg.get('profile')}"))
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
            img.thumbnail((760, 620))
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
            if i not in self.shapes or i >= len(self.leds):
                continue
            try:
                self.canvas.itemconfig(self.shapes[i], fill=hexc(self.leds[i]))
            except tk.TclError:
                pass
        for i, item in self.bar_shapes.items():
            if i >= len(self.leds):
                continue
            try:
                self.bar_canvas.itemconfig(item, fill=hexc(self.leds[i]))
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
        idx = None
        for item in self.canvas.find_withtag("zone"):
            tags = self.canvas.gettags(item)
            if "zone" in tags and self.canvas.find_closest(event.x, event.y)[0] == item:
                try:
                    idx = int(tags[-1])
                except ValueError:
                    idx = None
                break
        if idx is None:
            return
        # flash that single LED in a test colour
        try:
            self._post("/api/test_led", {"index": idx, "duration": 2.0})
        except Exception:
            pass

    def set_config(self, key, value):
        try:
            self._post("/api/config", {key: value})
        except Exception:
            pass
        if key in self.vars:
            var, lbl, fmt = self.vars[key]
            try:
                var.set(value)
                lbl.config(text=fmt.format(value))
            except Exception:
                pass

    # ---------- bar mode ----------
    def toggle_bar(self):
        self.bar = not self.bar
        r = self.root
        if self.bar:
            sw, sh_ = r.winfo_screenwidth(), r.winfo_screenheight()
            r.geometry(f"{BAR_W}x{sh_ - 40}+{sw - BAR_W - 8}+20")
            r.minsize(BAR_W, 400)
            self.wrap.pack_forget()
            self.bar_frame.pack(fill="both", expand=True)
        else:
            r.geometry(f"{W}x{H}+120+60")
            r.minsize(760, 520)
            self.bar_frame.pack_forget()
            self.wrap.pack(fill="both", expand=True)

    def _on_bar_click(self, event):
        idx = None
        for item in self.bar_canvas.find_withtag("bzone"):
            if self.bar_canvas.find_closest(event.x, event.y)[0] == item:
                try:
                    idx = int(self.bar_canvas.gettags(item)[-1])
                except ValueError:
                    idx = None
                break
        if idx is not None:
            try:
                self._post("/api/test_led", {"index": idx, "duration": 2.0})
            except Exception:
                pass


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
