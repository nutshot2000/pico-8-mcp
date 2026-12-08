"""Win32 window backend: drives the real PICO-8 window on the user's desktop.

Window lookup through EnumWindows, keys through keybd_event, screenshots by
grabbing the window's client rect from the screen (so the window is brought to
the front first). See backends/__init__.py for the interface.
"""
import ctypes
import subprocess
import time

NAME = "win32"


_procs = []  # ours, whatever the exe is called (taskkill only matches pico8.exe)


def launch(argv, cwd, width, height):
    p = subprocess.Popen(argv, close_fds=True, cwd=cwd,
                         creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    _procs.append(p)
    return p


def kill_all():
    ours = [p for p in _procs if p.poll() is None]
    for p in ours:
        p.kill()
        p.wait()
    _procs.clear()
    r = subprocess.run(["taskkill", "/IM", "pico8.exe", "/F"], capture_output=True)
    return r.returncode == 0 or bool(ours)


def describe(pid):
    return ""


_user32 = None


def _u32():
    global _user32
    if _user32 is None:
        _user32 = ctypes.windll.user32
        try:
            _user32.SetProcessDPIAware()
        except Exception:
            pass
    return _user32


def find_window(pid=None, title_substr="PICO-8"):
    """(hwnd, title) of the PICO-8 window to drive.

    pid given: that process's window or an error. Otherwise the first window
    titled like PICO-8's own ("PICO-8" / "CART.P8 (PICO-8)")."""
    u = _u32()
    found = []
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(hwnd, _):
        if u.IsWindowVisible(hwnd):
            n = u.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(hwnd, buf, n + 1)
                if title_substr.lower() in buf.value.lower():
                    wp = ctypes.c_ulong()
                    u.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(wp))
                    found.append((hwnd, buf.value, wp.value))
        return True

    u.EnumWindows(EnumProc(cb), 0)
    if pid:
        mine = [w for w in found if w[2] == int(pid)]
        if not mine:
            raise RuntimeError(f"no PICO-8 window for pid {pid} - it has not opened yet or was closed")
        return mine[0][:2]
    # PICO-8's own window is "PICO-8" or "CART.P8 (PICO-8)"; a browser tab titled
    # "...pico-8-mcp..." must not win just because it is higher in z-order
    real = [w for w in found if w[1].upper() == "PICO-8" or w[1].upper().endswith("(PICO-8)")]
    return (real or found or [(None, None)])[0][:2]


def alive(pid):
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    code = ctypes.c_ulong()
    ok = k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return bool(ok) and code.value == 259          # STILL_ACTIVE


# vk, scancode, extended
KEYMAP = {
    "x": (0x58, 0x2D, 0), "z": (0x5A, 0x2C, 0), "c": (0x43, 0x2E, 0), "v": (0x56, 0x2F, 0),
    "up": (0x26, 0x48, 1), "down": (0x28, 0x50, 1), "left": (0x25, 0x4B, 1), "right": (0x27, 0x4D, 1),
    "enter": (0x0D, 0x1C, 0), "esc": (0x1B, 0x01, 0), "p": (0x50, 0x19, 0), "space": (0x20, 0x39, 0),
    "r": (0x52, 0x13, 0), "f6": (0x75, 0x40, 0),
    "w": (0x57, 0x11, 0), "a": (0x41, 0x1E, 0), "s": (0x53, 0x1F, 0), "d": (0x44, 0x20, 0),
    "q": (0x51, 0x10, 0), "e": (0x45, 0x12, 0), "shift": (0x10, 0x2A, 0), "ctrl": (0x11, 0x1D, 0),
}
KEYS = tuple(KEYMAP)


def _key(vk, sc, ext, down):
    fl = (0x1 if ext else 0) | (0 if down else 0x2)
    _u32().keybd_event(vk, sc, fl, 0)


def key(name, down):
    _key(*KEYMAP[name], down)


def focus(hwnd):
    u = _u32()
    if u.GetForegroundWindow() != hwnd:
        # alt tap lets a background process take foreground. Only when needed: a lone Alt
        # landing in an already-foreground window arms its menu, which eats the next key press
        _key(0x12, 0x38, 0, True)
        _key(0x12, 0x38, 0, False)
        u.SetForegroundWindow(hwnd)
        time.sleep(0.5)
    return u.GetForegroundWindow() == hwnd


def grab(hwnd):
    """PIL image of the window's client area."""
    from PIL import ImageGrab
    u = _u32()
    # the grab copies screen pixels, so a window covering ours would be captured instead
    if u.GetForegroundWindow() != hwnd:
        focus(hwnd)

    class RECT(ctypes.Structure):
        _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    rc = RECT()
    u.GetClientRect(hwnd, ctypes.byref(rc))
    pt = POINT(0, 0)
    u.ClientToScreen(hwnd, ctypes.byref(pt))
    box = (pt.x, pt.y, pt.x + rc.r, pt.y + rc.b)
    return ImageGrab.grab(bbox=box, all_screens=True)
