"""Thin, dependency-light Windows layer (ctypes). Only imported on Windows."""
import ctypes, ctypes.wintypes as wt, time, os
import psutil

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

HWND = wt.HWND
user32.GetForegroundWindow.restype = HWND
user32.WindowFromPoint.argtypes = [wt.POINT]; user32.WindowFromPoint.restype = HWND
user32.GetAncestor.argtypes = [HWND, wt.UINT]; user32.GetAncestor.restype = HWND
user32.GetWindowThreadProcessId.argtypes = [HWND, ctypes.POINTER(wt.DWORD)]
user32.GetWindowRect.argtypes = [HWND, ctypes.POINTER(wt.RECT)]
user32.ScreenToClient.argtypes = [HWND, ctypes.POINTER(wt.POINT)]
user32.PostMessageW.argtypes = [HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.IsWindowVisible.argtypes = [HWND]
user32.IsIconic.argtypes = [HWND]
user32.SetForegroundWindow.argtypes = [HWND]
user32.BringWindowToTop.argtypes = [HWND]
user32.GetWindowTextW.argtypes = [HWND, wt.LPWSTR, ctypes.c_int]
user32.GetClassNameW.argtypes = [HWND, wt.LPWSTR, ctypes.c_int]
user32.AttachThreadInput.argtypes = [wt.DWORD, wt.DWORD, wt.BOOL]
WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, HWND, wt.LPARAM)

def set_dpi_aware():
    """Must run before any screen coordinates are used (fixes 125%/150% scaling)."""
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))   # per-monitor v2
    except Exception:
        try: ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
        except Exception: pass

# ---------- processes / elevation ----------
def self_is_admin():
    try: return bool(shell32.IsUserAnAdmin())
    except Exception: return False

def process_elevation(pid):
    """True/False, or None if it cannot be queried (access denied normally means
    the target runs at a HIGHER integrity level than we do, i.e. elevated)."""
    h = kernel32.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        tok = wt.HANDLE()
        if not advapi32.OpenProcessToken(h, 0x0008, ctypes.byref(tok)):   # TOKEN_QUERY
            return None
        try:
            el = wt.DWORD(); ret = wt.DWORD()
            if advapi32.GetTokenInformation(tok, 20, ctypes.byref(el), ctypes.sizeof(el), ctypes.byref(ret)):
                return bool(el.value)
            return None
        finally:
            kernel32.CloseHandle(tok)
    finally:
        kernel32.CloseHandle(h)

def ezviz_pids():
    out = []
    for p in psutil.process_iter(["name", "pid"]):
        n = (p.info["name"] or "").lower()
        if "ezviz" in n and "auto_continue" not in n and "continue" not in n:
            out.append(p.info["pid"])
    return out

# ---------- windows ----------
def _text(fn, hwnd):
    b = ctypes.create_unicode_buffer(256); fn(hwnd, b, 256); return b.value

def window_pid(hwnd):
    pid = wt.DWORD(); user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid)); return pid.value

def window_rect(hwnd):
    r = wt.RECT(); user32.GetWindowRect(hwnd, ctypes.byref(r)); return (r.left, r.top, r.right, r.bottom)

def top_windows(pids):
    res = []
    def cb(h, _):
        if window_pid(h) in pids and user32.IsWindowVisible(h):
            l, t, r, b = window_rect(h)
            if (r - l) > 300 and (b - t) > 200:
                res.append((h, _text(user32.GetWindowTextW, h), _text(user32.GetClassNameW, h), (l, t, r, b)))
        return True
    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return res

def main_window(pids):
    ws = top_windows(set(pids))
    if not ws: return None
    return max(ws, key=lambda w: (w[3][2] - w[3][0]) * (w[3][3] - w[3][1]))

def foreground():
    h = user32.GetForegroundWindow()
    return h, (window_pid(h) if h else 0)

def window_at(x, y):
    h = user32.WindowFromPoint(wt.POINT(int(x), int(y)))
    return h, (user32.GetAncestor(h, 2) if h else None)     # GA_ROOT

def is_minimized(hwnd):
    return bool(user32.IsIconic(hwnd))

# ---------- strategy 2: window messages (no cursor, no focus needed) ----------
WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0200, 0x0201, 0x0202
def post_click(x, y):
    """Post move/down/up directly to the window under (x, y). Cursor never moves."""
    h, root = window_at(x, y)
    if not h: return False, "no window at point"
    pt = wt.POINT(int(x), int(y)); user32.ScreenToClient(h, ctypes.byref(pt))
    lp = ((pt.y & 0xFFFF) << 16) | (pt.x & 0xFFFF)
    ok = user32.PostMessageW(h, WM_MOUSEMOVE, 0, lp)
    time.sleep(0.08)
    ok &= bool(user32.PostMessageW(h, WM_LBUTTONDOWN, 1, lp))
    time.sleep(0.09)
    ok &= bool(user32.PostMessageW(h, WM_LBUTTONUP, 0, lp))
    return bool(ok), f"posted to hwnd={h} client=({pt.x},{pt.y})"

# ---------- strategy 3: real input with proper hover + focus handling ----------
ULONG_PTR = ctypes.c_size_t
class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]
class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]
class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]
class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]
class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", _U)]
user32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]

def _send_mouse(flags, ax=0, ay=0):
    i = INPUT(); i.type = 0; i.mi = MOUSEINPUT(ax, ay, 0, flags, 0, 0)
    n = user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(INPUT))
    if n != 1: raise OSError(ctypes.get_last_error(), "SendInput rejected")

def _abs(x, y):
    l, t = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
    w, h = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
    return int((x - l) * 65535 / max(1, w - 1)), int((y - t) * 65535 / max(1, h - 1))

def _move(x, y):
    ax, ay = _abs(x, y); _send_mouse(0x0001 | 0x8000 | 0x4000, ax, ay)

def bring_to_front(hwnd):
    """Give EZVIZ focus WITHOUT minimising/restoring anything."""
    if is_minimized(hwnd): return False
    cur, _ = foreground()
    if cur == hwnd: return True
    t_fg = user32.GetWindowThreadProcessId(cur, None) if cur else 0
    t_me = kernel32.GetCurrentThreadId()
    if t_fg: user32.AttachThreadInput(t_me, t_fg, True)
    try:
        user32.BringWindowToTop(hwnd); user32.SetForegroundWindow(hwnd)
    finally:
        if t_fg: user32.AttachThreadInput(t_me, t_fg, False)
    time.sleep(0.25)
    return foreground()[0] == hwnd

def physical_click(x, y, ezviz_pids_set, ezviz_hwnd):
    """Real input. Restores cursor + previous foreground window afterwards."""
    prev_fg, _ = foreground()
    pt = wt.POINT(); user32.GetCursorPos(ctypes.byref(pt)); old = (pt.x, pt.y)
    if not bring_to_front(ezviz_hwnd):
        return False, "could not give EZVIZ focus"
    _, root = window_at(x, y)
    if not root or window_pid(root) not in ezviz_pids_set:
        return False, "another window covers the button; refusing to click"
    try:
        # approach path so the app sees hover/enter before the press
        for dx, dy in ((-60, -25), (-20, -8), (-4, -2), (0, 0)):
            _move(x + dx, y + dy); time.sleep(0.06)
        time.sleep(0.25)                      # hover highlight settles
        _send_mouse(0x0002); time.sleep(0.10)  # left down
        _send_mouse(0x0004)                    # left up
        time.sleep(0.15)
        return True, "physical click sent"
    finally:
        user32.SetCursorPos(old[0], old[1])
        if prev_fg and prev_fg != ezviz_hwnd:
            time.sleep(0.2); user32.SetForegroundWindow(prev_fg)

def relaunch_elevated(extra_args=""):
    import sys
    exe = sys.executable
    params = extra_args if getattr(sys, "frozen", False) else f'"{os.path.abspath(sys.argv[0])}" {extra_args}'
    return shell32.ShellExecuteW(None, "runas", exe, params, None, 1) > 32
