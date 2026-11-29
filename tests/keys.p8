pico-8 cartridge // http://www.pico-8.com
version 42
__lua__
-- static frame; a block while z is held (test_window.py)
function _draw() cls(1) if btn(4) then rectfill(32,32,95,95,8) end end
