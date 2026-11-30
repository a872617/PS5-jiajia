# -*- coding: utf-8 -*-
"""带符号/字符串注解的反汇编。"""
import bisect
import sys

from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

from inner_elf import Inner

E = Inner()
SYMS = [s for s in E.symbols() if s['value']]
SYMS.sort(key=lambda s: s['value'])
SYMV = [s['value'] for s in SYMS]

# 只保留函数/对象名，去掉 GCC_except_table 之类噪音
FUNCS = [s for s in SYMS if s['size']]
FUNCS.sort(key=lambda s: s['value'])
FUNCV = [s['value'] for s in FUNCS]

NAMES = {}
for s in SYMS:
    NAMES.setdefault(s['value'], s['name'])


def sym_at(va):
    """返回覆盖 va 的函数符号名（用 size 判断），否则最近的精确符号。"""
    i = bisect.bisect_right(FUNCV, va) - 1
    if i >= 0:
        s = FUNCS[i]
        if s['value'] <= va < s['value'] + s['size']:
            return s['name'] + ('+%#x' % (va - s['value']) if va != s['value'] else '')
    return NAMES.get(va)


def cstr_at(va, n=64):
    try:
        f = E.fo(va)
    except KeyError:
        return None
    b = bytes(E.d[f:f + n])
    e = b.find(b'\x00')
    if e < 0:
        return None
    b = b[:e]
    if len(b) < 2 or not all(32 <= c < 127 for c in b):
        return None
    return b.decode()


def annotate(va, n, limit=None, show_bytes=False):
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True
    data = E.read(va, n)
    lines = []
    for ins in md.disasm(data, va):
        note = ''
        if ins.mnemonic in ('call', 'jmp') and ins.operands and ins.operands[0].type == X86_OP_IMM:
            t = ins.operands[0].imm
            s = sym_at(t)
            note = '  ; -> %#x %s' % (t, s or '')
        for op in ins.operands:
            if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                t = ins.address + ins.size + op.mem.disp
                s = sym_at(t)
                c = cstr_at(t)
                note += '  ; [%#x]%s%s' % (t, ' ' + s if s else '', ' "%s"' % c if c else '')
        b = '%-22s' % ins.bytes.hex() if show_bytes else ''
        lines.append('%08X  %s%-8s %s%s' % (ins.address, b, ins.mnemonic, ins.op_str, note))
        if limit and len(lines) >= limit:
            break
    return lines


def show(va, n, limit=None, show_bytes=False):
    for line in annotate(va, n, limit, show_bytes):
        print(line)


if __name__ == '__main__':
    va = int(sys.argv[1], 0)
    n = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x100
    lim = int(sys.argv[3], 0) if len(sys.argv) > 3 else None
    show(va, n, lim)
