"""Tiny two-pass SM83 (Game Boy) assembler.

The opcode table is generated from smdis.op(), so anything this assembles
disassembles back to the same text. Supported syntax, one statement per line:

    org  $XXXX            set the address (CPU address of the next byte)
    name:                 label; '.name' is local to the last global label
    NAME equ expr         constant
    db   expr, "text", ...
    dw   expr, ...
    <instruction>         as smdis prints it, e.g. ld a,($c000) / ldh ($ff95),a
    ; comment

Expressions are Python expressions over labels/constants; $1f and %1010 work.
"""
import re
from smdis import op

def _templates():
    t = {}
    def add(code, length, text, kind):
        key = text
        if key not in t:
            t[key] = (code, length, kind)
    for o in range(256):
        if o == 0xcb:
            for c in range(256):
                l, s = op(bytes([0xcb, c, 0]), 0)
                add(bytes([0xcb, c]), 2, s, None)
            continue
        m = bytes([o, 0x34, 0x12])
        l, s = op(m, 0)
        if s.startswith('db '):
            continue
        if l == 1:
            add(bytes([o]), 1, s, None)
        elif l == 3:
            add(bytes([o]), 3, s.replace('$1234', '{}'), 'n16')
        elif o in (0x18, 0x20, 0x28, 0x30, 0x38):
            add(bytes([o]), 2, re.sub(r'\$[0-9a-f]{4}$', '{}', s), 'rel')
        elif o in (0xe0, 0xf0):
            add(bytes([o]), 2, s.replace('$ff34', '{}'), 'hram')
        elif o == 0x10:
            add(bytes([0x10, 0x00]), 2, 'stop', None)
        else:
            add(bytes([o]), 2, s.replace('$34', '{}'), 'n8')
    out = []
    for text, (code, length, kind) in t.items():
        lit = len(text.replace('{}', ''))
        rx = '^' + re.escape(text).replace(r'\{\}', '(.+)') + '$'
        out.append((lit, re.compile(rx), code, length, kind, text))
    out.sort(key=lambda x: -x[0])
    return out

TEMPLATES = _templates()

class AsmError(Exception):
    pass

def _num(expr):
    expr = re.sub(r'\$([0-9a-fA-F]+)', r'0x\1', expr)
    expr = re.sub(r'%([01]+)', r'0b\1', expr)
    return expr

class Assembler:
    def __init__(self):
        self.syms = {}
        self.chunks = []  # (addr, bytes)

    def _eval(self, expr, scope, final):
        e = _num(expr.strip())
        e = re.sub(r'(?<![\w.])\.(\w+)', lambda m: scope + '.' + m.group(1), e)
        names = {}
        def rep(m):
            k = m.group(0)
            if k in self.syms:
                key = '_s%d' % len(names)
                names[key] = self.syms[k]
                return key
            if re.match(r'^(0x|0b)', k) or k.isdigit():
                return k
            if final:
                raise AsmError('undefined symbol ' + k)
            key = '_s%d' % len(names)
            names[key] = 0
            return key
        e = re.sub(r'[A-Za-z_.][\w.]*|0x[0-9a-fA-F]+|0b[01]+', rep, e)
        return int(eval(e, {'__builtins__': {}}, names))

    def _encode(self, stmt, pc, scope, final):
        s = re.sub(r'\s+', ' ', stmt.strip().lower())
        s = re.sub(r'\s*,\s*', ',', s)
        # keep label case for expressions: match on lowercased, eval on original
        orig = re.sub(r'\s+', ' ', stmt.strip())
        orig = re.sub(r'\s*,\s*', ',', orig)
        for lit, rx, code, length, kind, text in TEMPLATES:
            m = rx.match(s)
            if not m:
                continue
            if kind is None:
                return code + b'' if length == len(code) else code
            # recover original-case operand at same span
            operand = orig[m.start(1):m.end(1)]
            if kind in ('n8',) and re.fullmatch(r'\(.*\)', operand.strip()):
                continue  # 'ld a,{}' must not swallow '(nn)' forms
            try:
                v = self._eval(operand, scope, final)
            except AsmError:
                raise
            except Exception:
                continue
            if kind == 'n16':
                if final and not -0x8000 <= v <= 0xffff:
                    raise AsmError('n16 out of range: ' + stmt)
                return code + bytes([v & 0xff, (v >> 8) & 0xff])
            if kind == 'n8':
                if final and not -0x80 <= v <= 0xff:
                    raise AsmError('n8 out of range: ' + stmt)
                return code + bytes([v & 0xff])
            if kind == 'hram':
                if final and not 0xff00 <= v <= 0xffff:
                    raise AsmError('ldh address not in $ff00-$ffff: ' + stmt)
                return code + bytes([v & 0xff])
            if kind == 'rel':
                d = v - (pc + 2)
                if final and not -128 <= d <= 127:
                    raise AsmError('jr out of range: ' + stmt)
                return code + bytes([d & 0xff])
        raise AsmError('cannot assemble: ' + stmt)

    def assemble(self, src):
        for final in (False, True):
            self.chunks = []
            pc = None
            cur = None
            scope = ''
            for lineno, raw in enumerate(src.splitlines(), 1):
                line = raw.split(';')[0].rstrip() if '"' not in raw else self._strip_comment(raw)
                if not line.strip():
                    continue
                try:
                    m = re.match(r'^\s*([A-Za-z_][\w]*)\s+equ\s+(.+)$', line)
                    if m:
                        self.syms[m.group(1)] = self._eval(m.group(2), scope, final)
                        continue
                    m = re.match(r'^\s*(\.?[A-Za-z_]\w*):(.*)$', line)
                    if m:
                        name = m.group(1)
                        if name.startswith('.'):
                            name = scope + name
                        else:
                            scope = name
                        if final and self.syms.get(name) != pc:
                            raise AsmError('label moved between passes: ' + name)
                        self.syms[name] = pc
                        line = m.group(2)
                        if not line.strip():
                            continue
                    parts = line.strip().split(None, 1)
                    kw = parts[0].lower()
                    arg = parts[1] if len(parts) > 1 else ''
                    if kw == 'org':
                        pc = self._eval(arg, scope, final)
                        cur = bytearray()
                        self.chunks.append((pc, cur))
                        continue
                    if pc is None:
                        raise AsmError('code before org')
                    if kw == 'db':
                        data = bytearray()
                        for item in self._split_args(arg):
                            if item.startswith('"'):
                                data += item[1:-1].encode('ascii')
                            else:
                                data.append(self._eval(item, scope, final) & 0xff)
                    elif kw == 'dw':
                        data = bytearray()
                        for item in self._split_args(arg):
                            v = self._eval(item, scope, final)
                            data += bytes([v & 0xff, (v >> 8) & 0xff])
                    else:
                        data = self._encode(line, pc, scope, final)
                    cur += data
                    pc += len(data)
                except AsmError as e:
                    raise AsmError('line %d: %s\n  %s' % (lineno, e, raw))
        return self.chunks

    @staticmethod
    def _strip_comment(raw):
        out, q = '', False
        for ch in raw:
            if ch == '"':
                q = not q
            if ch == ';' and not q:
                break
            out += ch
        return out.rstrip()

    @staticmethod
    def _split_args(arg):
        items, cur, q = [], '', False
        for ch in arg:
            if ch == '"':
                q = not q
            if ch == ',' and not q:
                items.append(cur.strip()); cur = ''
            else:
                cur += ch
        if cur.strip():
            items.append(cur.strip())
        return items
