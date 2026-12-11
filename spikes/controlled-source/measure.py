"""Windows live A/B/A using a tiny moving stripe on the Evnia, no capture client."""
import ctypes as c
from ctypes import wintypes as w
import json, time, urllib.request

u, g, dwm = c.windll.user32, c.windll.gdi32, c.windll.dwmapi
u.SetThreadDpiAwarenessContext(c.c_void_p(-4))  # physical pixels per monitor
cb = c.WINFUNCTYPE(w.BOOL, w.HANDLE, w.HDC, c.POINTER(w.RECT), w.LPARAM)
monitors = []
@cb
def enum(m, dc, rect, arg):
    r = rect.contents
    if (r.right-r.left,r.bottom-r.top)==(5120,1440): monitors.append((r.left,r.top))
    return True
u.EnumDisplayMonitors(None,None,enum,0)
assert len(monitors)==1, monitors
x,y=monitors[0]
u.CreateWindowExW.restype=w.HWND
u.CreateWindowExW.argtypes=[w.DWORD,w.LPCWSTR,w.LPCWSTR,w.DWORD,c.c_int,c.c_int,c.c_int,c.c_int,w.HWND,w.HMENU,w.HINSTANCE,w.LPVOID]
u.GetDC.argtypes=[w.HWND]; u.GetDC.restype=w.HDC
u.ShowWindow.argtypes=[w.HWND,c.c_int]; u.DestroyWindow.argtypes=[w.HWND]; u.ReleaseDC.argtypes=[w.HWND,w.HDC];u.GetForegroundWindow.restype=w.HWND
u.FillRect.argtypes=[w.HDC,c.POINTER(w.RECT),w.HBRUSH];g.CreateSolidBrush.restype=w.HBRUSH;g.DeleteObject.argtypes=[w.HANDLE]
def snap():
    d=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/state', timeout=4));assert d['config']['profile']=='film';return d['state']
def run(label,seconds,draw=None):
    a=snap(); t=time.perf_counter(); n=0
    while time.perf_counter()-t < seconds:
        if draw: draw(n); n+=1; time.sleep(max(0,t+n/40-time.perf_counter()))
        else:time.sleep(.1)
    b=snap();dt=time.perf_counter()-t
    total,fresh,repeat=[b[k]-a[k] for k in ('capture_frames','capture_fresh_frames','capture_repeated_frames')];assert total==fresh+repeat
    print(label, json.dumps(dict(seconds=round(dt,2),draws=n,samples=total,fresh=fresh,repeats=repeat,fresh_hz=round(fresh/dt,2),loop_hz=round(total/dt,2),hardware=b['hardware']),ensure_ascii=True),flush=True)
run('before',12)
fg=u.GetForegroundWindow();hw=u.CreateWindowExW(0x08000000|0x80|0x8|0x20,'STATIC','',0x80000000,x+64,y+8,48,16,None,None,None,None);assert hw
brushes=[g.CreateSolidBrush(color) for color in (0x383838,0x595959)]
dc=None
try:
    u.ShowWindow(hw,4);assert u.GetForegroundWindow()==fg;dc=u.GetDC(hw);assert dc
    def paint(i):
        for r,br in [(w.RECT(0,0,48,16),brushes[0]),(w.RECT(i%44,0,i%44+4,16),brushes[1])]:assert u.FillRect(dc,c.byref(r),br)
        g.GdiFlush();assert dwm.DwmFlush()==0
    run('moving',60,paint)
finally:
    if dc:u.ReleaseDC(hw,dc)
    u.DestroyWindow(hw)
    for br in brushes:g.DeleteObject(br)
run('after',12)
