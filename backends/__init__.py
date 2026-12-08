"""Platform primitives for the window tools; p8tools holds the logic.

A backend module provides:
  NAME, KEYS                          id; logical key names key() accepts
  launch(argv, cwd, width, height)    -> Popen (argv[0] is the exe)
  kill_all() -> bool                  stop the PICO-8s it may stop
  alive(pid) -> bool
  find_window(pid=None)               -> (handle, title); pid given and no window: RuntimeError;
                                         no pid: first PICO-8-looking window or (None, None)
  focus(handle) -> bool
  key(name, down)
  grab(handle) -> PIL.Image           client area, full size
  describe(pid) -> str                extra run_cart notes
  check()                             optional: raise if unusable here

PICO8_MCP_BACKEND=<NAME> overrides the platform default.
"""
import os
import sys

_REGISTRY = {
    "win32": ("backends.win32", lambda: os.name == "nt"),
    "xvfb": ("backends.xvfb", lambda: sys.platform.startswith("linux")),
}

_backend = None


def get():
    """The backend for this platform (cached)."""
    global _backend
    if _backend is not None:
        return _backend
    import importlib
    want = os.environ.get("PICO8_MCP_BACKEND", "").strip().lower()
    if want:
        if want not in _REGISTRY:
            raise RuntimeError(f"PICO8_MCP_BACKEND={want!r} is not one of: {', '.join(_REGISTRY)}")
        name = want
    else:
        name = next((n for n, (_, ok) in _REGISTRY.items() if ok()), None)
        if name is None:
            raise RuntimeError(f"the window tools (run_cart, send_keys, capture_game, play_script) have no backend for "
                               f"{sys.platform} yet; use simulate_cart for headless testing on this platform")
    _backend = importlib.import_module(_REGISTRY[name][0])
    if hasattr(_backend, "check"):
        _backend.check()
    return _backend
