# -*- coding: utf-8 -*-
"""扫描 .text，找出所有 rip 相对引用（数据地址/字符串）与 call 目标。"""
import sys

from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

from inner_elf import Inner

E = Inner()


def scan():
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True
    refs = []   # (insn_va, target_va, kind, text)
    calls = []
    data = E.read(0x0, 0x3d681)
    for ins in md.disasm(data, 0):
        for op in ins.operands:
            if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                t = ins.address + ins.size + op.mem.disp
                refs.append((ins.address, t, ins.mnemonic, '%s %s' % (ins.mnemonic, ins.op_str)))
        if ins.mnemonic == 'call' and ins.operands and ins.operands[0].type == X86_OP_IMM:
            calls.append((ins.address, ins.operands[0].imm))
    return refs, calls


REFS, CALLS = scan()


def refs_to(va):
    return [(a, m, s) for a, t, m, s in REFS if t == va]


def refs_in(lo, hi):
    return [(a, t, m, s) for a, t, m, s in REFS if lo <= t < hi]


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'refs':
        va = int(sys.argv[2], 0)
        for a, m, s in refs_to(va):
            print('%#x  %s' % (a, s))
    elif len(sys.argv) > 1 and sys.argv[1] == 'range':
        lo, hi = int(sys.argv[2], 0), int(sys.argv[3], 0)
        for a, t, m, s in refs_in(lo, hi):
            print('%#x -> %#x  %s' % (a, t, s))
    elif len(sys.argv) > 1 and sys.argv[1] == 'callers':
        va = int(sys.argv[2], 0)
        for a, t in CALLS:
            if t == va:
                print('%#x' % a)
