"""Linux backend: each run_cart gets its own private Xvfb display.

Nothing touches the user's desktop, focus or ~/.lexaloffle; keys go in via
XTest, frames come out via GetImage.
"""
import atexit
import os
import select
import shutil
import subprocess
import tempfile

NAME = "xvfb"

KEYSYMS = {k: k for k in "xzcvprwasdqe"} | {
    "up": "Up", "down": "Down", "left": "Left", "right": "Right", "enter": "Return", "esc": "Escape",
    "space": "space", "f6": "F6", "shift": "Shift_L", "ctrl": "Control_L"}
KEYS = tuple(KEYSYMS)

_sessions = {}   # pid -> dict(proc, xvfb, display, home, size, conn)
_current = None  # session the last focus() targeted; key() sends there


def check():
    if not shutil.which("Xvfb"):
        raise RuntimeError("the Linux window backend needs Xvfb (e.g. apt install xvfb / zypper in xorg-x11-server-Xvfb)")
    import Xlib  # noqa: F401  (python-xlib; uv sync installs it on Linux)


def _start_xvfb(width, height):
    r, w = os.pipe()
    # -r: no key auto-repeat, so a held key stays one press for the whole hold
    xvfb = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", f"{width}x{height}x24", "-nolisten", "tcp", "-r"],
                            pass_fds=(w,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    os.close(w)
    num = os.read(r, 16) if select.select([r], [], [], 10)[0] else b""
    os.close(r)
    if not num.strip():
        xvfb.kill()
        raise RuntimeError("Xvfb did not start")
    return xvfb, f":{num.strip().decode()}"


def launch(argv, cwd, width, height):
    xvfb, display = _start_xvfb(width, height)
    home = tempfile.mkdtemp(prefix="pico8-mcp-")
    env = {**os.environ, "DISPLAY": display, "SDL_VIDEODRIVER": "x11"}
    # private -home/-desktop: the user's config, saves and screenshots stay untouched. root_path
    # = the cart's folder, so a multicart's load("other.p8") finds its siblings (PICO-8 saves
    # -root_path into config.txt on exit: only safe with a private home, so not on Windows)
    cmd = [*argv, "-home", home, "-desktop", home, "-windowed", "1", "-root_path", cwd + os.sep]
    # stdout must not inherit the MCP server's: it is the JSON-RPC channel
    with open(os.path.join(home, "pico8.log"), "wb") as log:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                start_new_session=True)
    _sessions[proc.pid] = dict(proc=proc, xvfb=xvfb, display=display, home=home, size=(width, height), conn=None)
    return proc


def _end(s):
    if s["conn"]:
        s["conn"].close()
    for p in (s["proc"], s["xvfb"]):
        p.kill()
        p.wait()
    shutil.rmtree(s["home"], ignore_errors=True)


def kill_all():
    global _current
    any_alive = any(s["proc"].poll() is None for s in _sessions.values())
    for s in _sessions.values():
        _end(s)
    _sessions.clear()
    _current = None
    return any_alive


atexit.register(kill_all)


def alive(pid):
    s = _sessions.get(int(pid))
    return bool(s) and s["proc"].poll() is None


def describe(pid):
    s = _sessions[pid]
    w, h = s["size"]
    return (f"Running on private X display {s['display']} (Xvfb), not on your desktop. "
            f"Watch live: ffplay -f x11grab -video_size {w}x{h} -framerate 30 -i {s['display']}")


def _conn(s):
    if s["conn"] is None:
        from Xlib import display
        s["conn"] = display.Display(s["display"])
    return s["conn"]


def find_window(pid=None):
    if pid is None:
        live = [p for p in _sessions if alive(p)]
        if not live:
            return None, None
        pid = live[-1]
    s = _sessions.get(int(pid))
    if not s:
        raise RuntimeError(f"pid {pid} was not launched by run_cart - the Linux backend only drives its own carts")
    from Xlib import X
    d = _conn(s)
    # the display is ours alone: the first mapped, titled top-level window is PICO-8's
    for win in d.screen().root.query_tree().children:
        try:
            if win.get_attributes().map_state == X.IsViewable and (title := win.get_wm_name()):
                return (s, win), title
        except Exception:
            continue
    raise RuntimeError(f"no window yet for PICO-8 pid {pid}")


def focus(handle):
    global _current
    from Xlib import X
    s, win = handle
    win.set_input_focus(X.RevertToParent, X.CurrentTime)
    _conn(s).sync()
    _current = s
    return True


def key(name, down):
    from Xlib import X, XK
    from Xlib.ext import xtest
    if _current is None:
        raise RuntimeError("no focused PICO-8 window")
    d = _conn(_current)
    xtest.fake_input(d, X.KeyPress if down else X.KeyRelease, d.keysym_to_keycode(XK.string_to_keysym(KEYSYMS[name])))
    d.sync()


def grab(handle):
    from PIL import Image
    from Xlib import X
    s, win = handle
    g = win.get_geometry()
    raw = win.get_image(0, 0, g.width, g.height, X.ZPixmap, 0xFFFFFFFF)
    return Image.frombytes("RGB", (g.width, g.height), raw.data, "raw", "BGRX")
