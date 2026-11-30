"""Window tools end to end: run_cart, play_script, stop_cart.

    uv run python test_window.py          # tests/stub_window.py stands in for PICO-8 (CI)
    uv run python test_window.py --real   # real PICO-8 (PICO8_EXE)
"""
import os
import sys
from pathlib import Path

from PIL import Image, ImageChops
import io

import backends
import p8tools

HERE = Path(__file__).parent
if "--real" not in sys.argv:
    # base interpreter: a Windows venv python.exe is a launcher whose pid isn't the window's
    p8tools._pico8_cmd = lambda: [getattr(sys, "_base_executable", sys.executable), str(HERE / "tests" / "stub_window.py")]

STUB_LOG = HERE / "tmp" / "stub_events.log"
(HERE / "tmp").mkdir(exist_ok=True)
STUB_LOG.unlink(missing_ok=True)
os.environ["STUB_LOG"] = str(STUB_LOG)  # inherited by the stub
S = 128
pid = p8tools.run_cart(HERE / "tests" / "keys.p8", 256, 256)
try:
    png, title, log = p8tools.play_script("wait:300 shot down:z wait:1200 shot up:z wait:300 shot", shot_size=S)
    strip = Image.open(io.BytesIO(png)).convert("RGB")
    strip.save(HERE / "tmp" / "test_window.png")  # look at this when an assert fails
    idle, held, after = (strip.crop((i * (S + 4), 0, i * (S + 4) + S, S - 14)) for i in range(3))  # skip shot labels
    assert title.endswith("(PICO-8)"), title
    assert ImageChops.difference(idle, after).getbbox() is None, "idle frames differ"
    events = STUB_LOG.read_text().split("\n") if STUB_LOG.exists() else ["(real PICO-8: no event log)"]
    assert ImageChops.difference(idle, held).getbbox(), f"holding z changed nothing; stub saw: {' | '.join(events)}"
    # PICO-8 looks for load()'s carts in root_path: the cart's own folder, for multicarts
    if STUB_LOG.exists() and backends.get().NAME == "xvfb":
        assert f"root_path {HERE / 'tests'}{os.sep}" in events, f"root_path not the cart's folder: {events[0]}"
    print("PASS", backends.get().NAME, title, log)
finally:
    p8tools.stop_cart()
assert not backends.get().alive(pid), "cart still running after stop_cart"
