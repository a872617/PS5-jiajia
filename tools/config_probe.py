# -*- coding: utf-8 -*-
"""定位配置文件的加载/保存/默认值调用点与路径字符串。"""
import sys

from inner_elf import Inner
from xrefs import CALLS, refs_to

E = Inner()

NAMES = {0x37b80: 'config_load', 0x39340: 'config_save', 0x37720: 'config_set_defaults'}


def main():
    print('== call sites ==')
    for a, t in CALLS:
        if t in NAMES:
            print('%#x -> %s' % (a, NAMES[t]))

    print('== path/mode strings ==')
    for pat in (b'/data', b'overlay', b'.ini', b'config', b'wb', b'w+', b'mkdir', b'fopen'):
        hits = E.find_string(pat)
        for va, fo in hits[:8]:
            try:
                s = E.cstr(va, 64)
            except Exception:
                s = '?'
            if len(s) <= 60:
                print('%r %#x %r' % (pat, va, s))


if __name__ == '__main__':
    main()
