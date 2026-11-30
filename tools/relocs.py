# -*- coding: utf-8 -*-
"""把 .rela.dyn 里落在代码段的项解析出来，看实际调用了哪些导入函数。"""
import bisect
import struct
import sys

from inner_elf import Inner

E = Inner()
SEC = {s['name']: s for s in E.secs}
RELA = SEC.get('.rela.dyn')
DYNSYM = SEC.get('.dynsym')
DYNSTR = SEC.get('.dynstr')


def sym_name(idx):
    o = DYNSYM['offset'] + idx * 24
    nm, info, other, shndx, value, size = struct.unpack_from('<IBBHQQ', E.d, o)
    s = DYNSTR['offset'] + nm
    e = E.d.find(b'\x00', s)
    return E.d[s:e].decode('utf-8', 'replace')


def relocs():
    out = {}
    for i in range(0, RELA['size'], 24):
        off, info, add = struct.unpack_from('<QQq', E.d, RELA['offset'] + i)
        typ = info & 0xffffffff
        sym = info >> 32
        out[off] = (typ, sym, add)
    return out


R = relocs()
print('relocs:', len(R))


def show(va):
    if va in R:
        typ, sym, add = R[va]
        print('%#x type=%d sym=%d add=%#x %s' % (va, typ, sym, add, sym_name(sym) if sym else ''))
    else:
        print('%#x no reloc' % va)


if __name__ == '__main__':
    for a in sys.argv[1:]:
        show(int(a, 0))
