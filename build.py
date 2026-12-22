"""Build the Catrap battery save patches.

    python3 build.py [--rom PATH] [--sgb-bps PATH]

Inputs (defaults in roms/, which git ignores):
    Catrap (USA).gb                         the original cartridge dump
    Catrap (USA) (SGB Enhanced 1.1).bps     the SGB patch (optional)

Outputs:
    patches/Catrap (USA) (Battery Save).bps
    patches/Catrap (USA) (SGB Enhanced 1.1) (Battery Save).bps
    build/   the patched ROMs, for testing
"""
import argparse, os, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
from gbasm import Assembler
import bps

ROM_CRC = 0xADB96150    # Catrap (USA).gb
SGB_CRC = 0xFE464E0D    # Catrap (USA) (SGB Enhanced 1.1).gb, i.e. after the SGB patch

PLAIN = 'Catrap (USA) (Battery Save)'
SGB = 'Catrap (USA) (SGB Enhanced 1.1) (Battery Save)'

# The bytes each hook replaces. Identical in both bases; checked before patching.
EXPECTED = {
    0x0173: bytes.fromhex('cd6d02'),     # call $026d
    0x053A: bytes.fromhex('3e00e0fb'),   # ld a,$00 / ldh ($fffb),a
    0x1D72: bytes.fromhex('3e01e09e'),   # ld a,$01 / ldh ($ff9e),a
}

def file_offset(addr):
    """Home bank code is at its address; $4000-$7FFF code goes in bank 3."""
    return addr if addr < 0x4000 else 0xC000 + (addr - 0x4000)

def apply_code(rom, chunks):
    for addr, data in chunks:
        off = file_offset(addr)
        old = bytes(rom[off:off + len(data)])
        if addr in EXPECTED:
            if old != EXPECTED[addr]:
                raise SystemExit('unexpected bytes at $%04X: %s' % (addr, old.hex()))
        elif len(set(old)) != 1 or old[0] not in (0x00, 0xFF):
            raise SystemExit('$%04X-$%04X is not free space: %s' % (addr, addr + len(data) - 1, old.hex()))
        rom[off:off + len(data)] = data

def fix_header(rom):
    rom[0x147] = 0x03   # MBC1+RAM+BATTERY
    rom[0x148] = 0x01   # 64 KiB ROM
    rom[0x149] = 0x02   # 8 KiB RAM
    x = 0
    for i in range(0x134, 0x14D):
        x = (x - rom[i] - 1) & 0xFF
    rom[0x14D] = x
    s = (sum(rom) - rom[0x14E] - rom[0x14F]) & 0xFFFF
    rom[0x14E], rom[0x14F] = s >> 8, s & 0xFF

def build(base, chunks):
    out = bytearray(base) + b'\xFF' * (0x10000 - len(base))
    apply_code(out, chunks)
    fix_header(out)
    return bytes(out)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--rom', default=os.path.join(HERE, 'roms', 'Catrap (USA).gb'))
    ap.add_argument('--sgb-bps', default=os.path.join(HERE, 'roms', 'Catrap (USA) (SGB Enhanced 1.1).bps'))
    a = ap.parse_args()

    rom = open(a.rom, 'rb').read()
    if zlib.crc32(rom) != ROM_CRC:
        raise SystemExit('%s has CRC32 %08X, expected %08X' % (a.rom, zlib.crc32(rom), ROM_CRC))
    bases = [(PLAIN, rom)]
    if os.path.exists(a.sgb_bps):
        sgb = bps.apply(rom, open(a.sgb_bps, 'rb').read())
        if zlib.crc32(sgb) != SGB_CRC:
            raise SystemExit('SGB patch gave CRC32 %08X, expected %08X' % (zlib.crc32(sgb), SGB_CRC))
        bases.append((SGB, sgb))
    else:
        print('SGB patch not found at %s; building the plain patch only' % a.sgb_bps)

    chunks = Assembler().assemble(open(os.path.join(HERE, 'src', 'battery.asm')).read())
    os.makedirs(os.path.join(HERE, 'patches'), exist_ok=True)
    os.makedirs(os.path.join(HERE, 'build'), exist_ok=True)
    for name, base in bases:
        out = build(base, chunks)
        patch = bps.create(base, out)
        assert bps.apply(base, patch) == out
        open(os.path.join(HERE, 'build', name + '.gb'), 'wb').write(out)
        open(os.path.join(HERE, 'patches', name + '.bps'), 'wb').write(patch)
        print('%-50s patch %4d bytes, ROM CRC32 %08X' % (name, len(patch), zlib.crc32(out)))

if __name__ == '__main__':
    main()
