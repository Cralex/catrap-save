"""Minimal BPS patch reader and writer.

    python3 bps.py SOURCE PATCH OUTPUT     apply a patch
"""
import sys, zlib

class BPSError(Exception):
    pass

def _read_num(p, i):
    d, s = 0, 1
    while True:
        x = p[i]; i += 1
        d += (x & 0x7F) * s
        if x & 0x80:
            return d, i
        s <<= 7
        d += s

def _write_num(n):
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        if n == 0:
            out.append(0x80 | x)
            return out
        out.append(x)
        n -= 1

def apply(src, patch):
    """Return the patched bytes. Raises BPSError if any checksum is wrong."""
    p = patch
    if p[:4] != b'BPS1':
        raise BPSError('not a BPS patch')
    end = len(p) - 12
    sc, tc, pc = [int.from_bytes(p[end + k * 4:end + k * 4 + 4], 'little') for k in range(3)]
    if zlib.crc32(p[:-4]) != pc:
        raise BPSError('patch file is damaged')
    if zlib.crc32(src) != sc:
        raise BPSError('wrong source file (CRC32 %08X, patch expects %08X)' % (zlib.crc32(src), sc))
    i = 4
    _, i = _read_num(p, i)
    ts, i = _read_num(p, i)
    ms, i = _read_num(p, i)
    i += ms
    out = bytearray(ts)
    o = sr = tr = 0
    while i < end:
        d, i = _read_num(p, i)
        cmd, n = d & 3, (d >> 2) + 1
        if cmd == 0:
            out[o:o + n] = src[o:o + n]; o += n
        elif cmd == 1:
            out[o:o + n] = p[i:i + n]; i += n; o += n
        else:
            v, i = _read_num(p, i)
            v = (-1 if v & 1 else 1) * (v >> 1)
            if cmd == 2:
                sr += v
                out[o:o + n] = src[sr:sr + n]; o += n; sr += n
            else:
                tr += v
                for _ in range(n):
                    out[o] = out[tr]; o += 1; tr += 1
    if zlib.crc32(out) != tc:
        raise BPSError('patched result has the wrong checksum')
    return bytes(out)

def create(src, tgt):
    """Return a BPS patch turning src into tgt (simple, linear diff)."""
    p = bytearray(b'BPS1')
    p += _write_num(len(src)) + _write_num(len(tgt)) + _write_num(0)
    i, n, tgt_rel = 0, len(tgt), 0
    lit = bytearray()
    def flush():
        nonlocal lit
        if lit:
            p.extend(_write_num(((len(lit) - 1) << 2) | 1))
            p.extend(lit)
            lit = bytearray()
    while i < n:
        j = i
        while j < n and j < len(src) and src[j] == tgt[j]:
            j += 1
        if j - i >= 4 or (j > i and j == n):          # SourceRead
            flush()
            p += _write_num(((j - i - 1) << 2) | 0)
            i = j
            continue
        if i > 0:                                       # TargetCopy for runs
            j = i
            while j < n and tgt[j] == tgt[i - 1] and not (j < len(src) and src[j] == tgt[j]):
                j += 1
            if j - i >= 6:
                flush()
                p += _write_num(((j - i - 1) << 2) | 3)
                off = (i - 1) - tgt_rel
                p += _write_num((abs(off) << 1) | (1 if off < 0 else 0))
                tgt_rel = j - 1
                i = j
                continue
        lit.append(tgt[i])                              # TargetRead
        i += 1
    flush()
    for v in (zlib.crc32(src), zlib.crc32(tgt)):
        p += v.to_bytes(4, 'little')
    p += zlib.crc32(p).to_bytes(4, 'little')
    return bytes(p)

if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    src = open(sys.argv[1], 'rb').read()
    out = apply(src, open(sys.argv[2], 'rb').read())
    open(sys.argv[3], 'wb').write(out)
    print('wrote', sys.argv[3])
