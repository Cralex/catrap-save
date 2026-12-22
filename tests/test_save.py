"""Emulator tests for the battery save patch, using PyBoy.

    pip install pyboy
    python3 build.py
    python3 tests/test_save.py

Runs every scenario on each ROM in build/. The menu and button timings are
for Catrap (USA); they were found by watching screenshots.
"""
import io, os, sys, glob, logging
logging.disable(logging.WARNING)
from pyboy import PyBoy

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PROGRESS, MIRROR, COUNT, ROUND, EDIT = 0xD4F7, 0xD976, 0xD55B, 0xFFA3, 0xC6A3
COPY1, COPY2, COPY_LEN = 0x000, 0x200, 274

class Game:
    def __init__(self, rom, ram=None):
        kw = {'ram_file': io.BytesIO(ram)} if ram is not None else {}
        self.p = PyBoy(rom, window='null', sound_emulated=False, **kw)

    def tick(self, n=1):
        for _ in range(n):
            self.p.tick()

    def press(self, button, hold=4, after=20):
        self.p.button_press(button); self.tick(hold)
        self.p.button_release(button); self.tick(after)

    def to_menu(self):
        self.tick(300); self.press('start'); self.tick(60)
        return self

    def menu_item(self, n):
        for _ in range(n):
            self.press('down')
        self.press('a'); self.tick(200)

    def mem(self, addr, n):
        return bytes(self.p.memory[addr:addr + n])

    def poke(self, addr, data):
        for i, v in enumerate(data):
            self.p.memory[addr + i] = v

    def power_off(self):
        out = io.BytesIO()
        self.p.stop(ram_file=out)
        return bytearray(out.getvalue())

def copy_ok(ram, base):
    c = ram[base:base + COPY_LEN]
    return c[:5] == b'CTRP\x01' and (sum(c[:272]) & 0xFFFF) == (c[272] | c[273] << 8)

def clear_round_1(rom):
    """Play round 1 for real (walk right), back to the menu, power off."""
    g = Game(rom).to_menu()
    g.press('a'); g.tick(600)
    for _ in range(12):
        g.p.button_press('right'); g.tick(40); g.p.button_release('right'); g.tick(20)
    g.tick(600)
    return g.power_off()

def test_fresh_cart_gets_a_save(rom):
    g = Game(rom).to_menu()
    ram = g.power_off()
    assert copy_ok(ram, COPY1) and copy_ok(ram, COPY2)

def test_round_clear_survives_power_off(rom):
    ram = clear_round_1(rom)
    assert ram[COPY1 + 5] == 1, 'round 1 not marked cleared in save'
    g = Game(rom, ram).to_menu()
    assert g.mem(PROGRESS, 1) == b'\x01'
    assert g.mem(ROUND, 1) == b'\x01', 'PLAY should resume at round 2'
    assert g.mem(MIRROR, 101) == g.mem(PROGRESS, 101)
    g.power_off()

def test_password_progress_and_round(rom):
    """Progress set as a password would set it is saved and reloaded intact."""
    g = Game(rom).to_menu()
    progress = bytes([1] * 12 + [0] * 88)
    g.poke(PROGRESS, progress); g.poke(MIRROR, progress)
    g.poke(COUNT, [12]); g.poke(MIRROR + 101, [12]); g.poke(ROUND, [12])
    g.menu_item(3)                  # OUTPUT PASSWORD, then back to the menu
    g.press('a'); g.tick(120)
    ram = g.power_off()
    g = Game(rom, ram).to_menu()
    assert g.mem(PROGRESS, 100) == progress
    assert g.mem(COUNT, 1) == b'\x0c' and g.mem(ROUND, 1) == b'\x0c'
    g.power_off()

def test_edited_level_survives_power_off(rom):
    g = Game(rom).to_menu()
    g.menu_item(4)                  # EDIT menu
    g.press('a'); g.tick(200)       # edit slot 1
    for _ in range(3):
        g.press('a'); g.press('right')
    g.press('select'); g.tick(200)  # leave the editor, back to the EDIT menu
    slots = g.mem(EDIT, 165)
    assert any(slots), 'editor did not store the level'
    ram = g.power_off()             # still in the EDIT menu
    g = Game(rom, ram).to_menu()
    assert g.mem(EDIT, 165) == slots
    g.power_off()

def test_damaged_copy_falls_back_and_repairs(rom):
    ram = clear_round_1(rom)
    good = bytes(ram[COPY1:COPY1 + COPY_LEN])
    ram[COPY1 + 50] ^= 0xFF
    g = Game(rom, ram).to_menu()
    assert g.mem(PROGRESS, 1) == b'\x01'
    ram = g.power_off()
    assert bytes(ram[COPY1:COPY1 + COPY_LEN]) == good

def test_both_copies_damaged_starts_fresh(rom):
    ram = clear_round_1(rom)
    ram[COPY1 + 50] ^= 0xFF
    ram[COPY2 + 50] ^= 0xFF
    g = Game(rom, ram).to_menu()
    assert g.mem(PROGRESS, 100) == bytes(100) and g.mem(ROUND, 1) == b'\x00'
    g.power_off()

def main():
    roms = sorted(glob.glob(os.path.join(HERE, 'build', '*.gb')))
    if not roms:
        raise SystemExit('no ROMs in build/; run build.py first')
    tests = [v for k, v in globals().items() if k.startswith('test_')]
    failed = 0
    for rom in roms:
        print(os.path.basename(rom))
        for t in tests:
            try:
                t(rom)
                print('  ok    ', t.__name__)
            except AssertionError as e:
                failed += 1
                print('  FAIL  ', t.__name__, e)
    print('%d failed' % failed if failed else 'all passed')
    sys.exit(1 if failed else 0)

if __name__ == '__main__':
    main()
