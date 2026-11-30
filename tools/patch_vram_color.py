# -*- coding: utf-8 -*-
"""v1.0.20 显存颜色修复：把 cave 0xD90C0 里的档位映射从「剩余」改成「已用」。

背景（见 NOTES_vram_color.md / 本次分析）：
- 显存标签文字 = "%.1fG/2.3G"，数值是 **已用 GB**（与内存那行同一条
  get_page_table_stats 减法：total - free = used）。
- 但 cave 0xD90C0 的两处档位判断按「剩余」写：0 -> 红、1 -> 黄、>=2 -> 绿，
  于是空闲(0.x)显示红、占用高(2.x)显示绿。
- 第一处（0xD90F1 区块）算的是写回配置槽的颜色；
  第二处（0xD91F9 区块）算的是直接调 TextColor setter 的颜色——屏幕上看到的
  实时颜色来自第二处。上一次只改了第一处，所以"颜色不变"。
- 本脚本把 **两处** 的默认值/零档值对调：0 -> 绿(0)、1 -> 黄(1)、>=2 -> 红(2)。
"""
import hashlib
import socket
import sys
import time
import urllib.request

from inner_elf import Inner

HOST = '192.168.31.50'
SRC = r'C:\Users\Administrator\Desktop\PS5加加_v1.0.20 (1)\PS5加加_v1.0.20\PS5加加_v1.0.20.elf'
DST = r'C:\Users\Administrator\Desktop\PS5加加_显存颜色修复.elf'

MOV0 = bytes.fromhex('41b800000000')   # mov r8d, 0
MOV2 = bytes.fromhex('41b802000000')   # mov r8d, 2

# 两处档位块：(默认值地址, 零档地址)
BLOCKS = [(0xD90F1, 0xD90FC), (0xD91F9, 0xD9204)]


def main(inject=False):
    e = Inner(SRC)
    d = bytearray(e.outer)
    base = e.base

    for a, b in BLOCKS:
        fa, fb = base + e.fo(a), base + e.fo(b)
        assert bytes(d[fa:fa + 6]) == MOV0, (hex(a), d[fa:fa + 6].hex())
        assert bytes(d[fb:fb + 6]) == MOV2, (hex(b), d[fb:fb + 6].hex())
        d[fa:fa + 6] = MOV2     # 默认档（ecx>=2）-> 红
        d[fb:fb + 6] = MOV0     # ecx<=0        -> 绿
        print('patch %#x: mov r8d,0 -> 2 ; %#x: mov r8d,2 -> 0' % (a, b))

    # 复核
    for a, b in BLOCKS:
        fa, fb = base + e.fo(a), base + e.fo(b)
        assert bytes(d[fa:fa + 6]) == MOV2 and bytes(d[fb:fb + 6]) == MOV0

    open(DST, 'wb').write(d)
    md5 = hashlib.md5(d).hexdigest()
    print('out:', DST)
    print('size:', len(d), 'md5:', md5)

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
