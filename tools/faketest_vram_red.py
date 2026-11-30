# -*- coding: utf-8 -*-
"""显存假值测试：在"已修好颜色"的 ELF 上把显存数值强制成 2.1G（应显示红色）。

改了颜色档位后，cave 0xD90C0 对 text 的整数部分分档：
  0 -> 绿、1 -> 黄、>=2 -> 红
把数值固定为 2.1 → 文字 "2.1G/2.3G" → 解析出 2 → 红色。

假值做法（和 notes 里一样）：
  0x34F99  8B8540FEFFFF  ->  B8 34080000 90   (mov eax,2100 ; nop)
  0x34FA3  2B45B0        ->  909090           (去掉 sub eax,[rbp-0x50])
  数值 = imm * 0.001 GB
"""
import hashlib
import socket
import struct
import sys
import time
import urllib.request

from inner_elf import Inner

HOST = '192.168.31.50'
SRC = r'C:\Users\Administrator\Desktop\PS5加加_显存颜色修复.elf'
DST = r'C:\Users\Administrator\Desktop\PS5加加_显存假值2.1G_红测试.elf'

MOV0 = bytes.fromhex('41b800000000')
MOV2 = bytes.fromhex('41b802000000')
BLOCKS = [(0xD90F1, 0xD90FC), (0xD91F9, 0xD9204)]

FAKE_GB = 2150  # 2.1G


def main(inject=False):
    e = Inner(SRC)
    d = bytearray(e.outer)
    base = e.base

    # 先确认这是"已修颜色"的版本（两处都已对调）
    for a, b in BLOCKS:
        assert bytes(d[base + e.fo(a):base + e.fo(a) + 6]) == MOV2, '颜色修复不在 %#x' % a
        assert bytes(d[base + e.fo(b):base + e.fo(b) + 6]) == MOV0, '颜色修复不在 %#x' % b

    # 强制显存数值
    a = base + e.fo(0x34F99)
    b = base + e.fo(0x34FA3)
    assert bytes(d[a:a + 6]) == bytes.fromhex('8b8540feffff'), d[a:a + 6].hex()
    assert bytes(d[b:b + 3]) == bytes.fromhex('2b45b0'), d[b:b + 3].hex()
    d[a:a + 6] = b'\xb8' + struct.pack('<I', FAKE_GB) + b'\x90'
    d[b:b + 3] = bytes.fromhex('909090')

    open(DST, 'wb').write(d)
    print('patched value -> %.1fG' % (FAKE_GB / 1000.0))
    print('out:', DST)
    print('size:', len(d), 'md5:', hashlib.md5(d).hexdigest())

    if inject:
        unload_and_inject(d)


def unload_and_inject(d):
    try:
        urllib.request.urlopen(urllib.request.Request(
            'http://%s:8585/api/unload' % HOST, data=b'', method='POST'), timeout=4)
        print('unload sent')
    except Exception as ex:
        print('unload:', ex)
    for _ in range(20):
        s = socket.socket()
        s.settimeout(1)
        try:
            s.connect((HOST, 8585))
            s.close()
            time.sleep(0.5)
        except Exception:
            break
    time.sleep(1)
    s = socket.socket()
    s.settimeout(20)
    s.connect((HOST, 9021))
    s.sendall(bytes(d))
    try:
        s.shutdown(socket.SHUT_WR)
    except Exception:
        pass
    s.close()
    print('INJECTED')


if __name__ == '__main__':
    main('--inject' in sys.argv)
