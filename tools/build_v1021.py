# -*- coding: utf-8 -*-
"""v1.0.21 补丁：
1) 显存颜色档位（沿用 v1.0.20 的修复）
2) 配置默认值 = 作者当前在用的配置（字体 14 / 高 24 / 居中 / 偏移 0 /
   背景 #000000 0.70 / 全部颜色 #878787 / cclk,gclk,pwr 关闭）
3) 配置文件生成失败时，额外写一份到 /user/data/overlay/config.ini

做法：
- 复用已无调用者的 CreateLabel(0xbd0..0x1090) 区域放两段新代码：
  * 0xbd0  my_defaults: 调原 config_set_defaults 后覆盖字段（两个调用点改指它）
  * 0xE80  save_alt:    先按原路径 config_save，再写 /user/data/overlay/config.ini
- config_load 找不到文件时的那次 config_save(0x37D05) 改指 save_alt
"""
import hashlib
import socket
import struct
import sys
import time
import urllib.request

from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from keystone import Ks, KS_ARCH_X86, KS_MODE_64

from inner_elf import Inner

SRC = r'C:\Users\Administrator\Desktop\PS5加加_v1.0.20 (1)\PS5加加_v1.0.20\PS5加加_v1.0.20.elf'
DST = r'C:\Users\Administrator\Desktop\PS5加加_v4.15.elf'
HOST = '192.168.31.50'

G_CONFIG = 0xcedd8
PATH_USER = 0x5f640      # "/user/data/overlay/config.ini"
CONFIG_SAVE = 0x39340
CONFIG_DEFAULTS = 0x37720

MY_DEFAULTS = 0xbd0
SAVE_ALT = 0xE80

# 目标默认值
FONT_SIZE = 14
BAR_HEIGHT = 24.0
BG_OPACITY = 0.70
COLOR_HEX = '#878787'
COLOR_BYTES = struct.pack('<Q', 0x0037383738373823)   # "#878787\0"
GRAY = struct.pack('<f', 135.0 / 255.0)
ENABLED_OFF = {3, 5, 10}   # cclk, gclk, pwr 关闭


def asm(code, addr, labels=None):
    ks = Ks(KS_ARCH_X86, KS_MODE_64)

    def resolver(name, address):
        return (labels or {}).get(name, 0)

    ks.sym_resolver = resolver
    enc, cnt = ks.asm(code, addr=addr)
    if enc is None:
        raise RuntimeError('keystone failed: %r' % cnt)
    return bytes(enc)


def build_defaults():
    q = struct.unpack('<Q', COLOR_BYTES)[0]
    g = struct.unpack('<I', GRAY)[0]
    bh = struct.unpack('<I', struct.pack('<f', BAR_HEIGHT))[0]
    op = struct.unpack('<I', struct.pack('<f', BG_OPACITY))[0]
    parts = []
    addr = MY_DEFAULTS

    def emit(code):
        nonlocal addr
        b = asm(code, addr)
        parts.append(b)
        addr += len(b)

    def call(target):
        nonlocal addr
        parts.append(b'\xe8' + struct.pack('<i', target - (addr + 5)))
        addr += 5

    emit('push rbx; mov rbx, rdi')
    call(CONFIG_DEFAULTS)
    emit(f'''
        mov byte ptr [rbx], 1
        mov dword ptr [rbx+4], 0
        mov dword ptr [rbx+8], 1
        mov dword ptr [rbx+0xc], 0
        mov dword ptr [rbx+0x10], 0
        mov dword ptr [rbx+0x14], {FONT_SIZE:#x}
        mov dword ptr [rbx+0x18], {bh:#x}
        mov byte ptr [rbx+0x1c], 1
        movabs rax, 0x0030303030303023
        mov qword ptr [rbx+0x1d], rax
        mov dword ptr [rbx+0x34], {op:#x}
        lea rsi, [rbx+0x70]
        xor ecx, ecx
    L1:
        xor eax, eax
        cmp ecx, 3
        je L2
        cmp ecx, 5
        je L2
        cmp ecx, 0xa
        je L2
        mov al, 1
    L2:
        mov byte ptr [rsi], al
        movabs rdx, {q:#x}
        mov qword ptr [rsi+1], rdx
        mov edx, {g:#x}
        mov dword ptr [rsi+0xc], edx
        mov dword ptr [rsi+0x10], edx
        mov dword ptr [rsi+0x14], edx
        add rsi, 0x1c
        inc ecx
        cmp ecx, 0xc
        jl L1
        pop rbx
        ret
    ''')
    return b''.join(parts)


def build_save_alt():
    parts = []
    addr = SAVE_ALT

    def emit(code):
        nonlocal addr
        b = asm(code, addr)
        parts.append(b)
        addr += len(b)

    emit('push rdi; push rsi; push rax')
    emit('call %#x' % CONFIG_SAVE)
    for op, target in ((b'\x48\x8d\x3d', G_CONFIG), (b'\x48\x8d\x35', PATH_USER)):
        disp = target - (addr + 7)
        parts.append(op + struct.pack('<i', disp))
        addr += 7
    emit('call %#x' % CONFIG_SAVE)
    emit('pop rax; pop rsi; pop rdi; ret')
    return b''.join(parts)


def patch_call(d, va, target, base, fo):
    off = base + fo(va)
    pre = 0
    if d[off] == 0x67:          # 有些调用点带地址前缀 67 e8
        pre = 1
    assert d[off + pre] == 0xE8, 'not a call at %#x: %02x' % (va, d[off + pre])
    nxt = va + pre + 5
    rel = target - nxt
    d[off + pre + 1:off + pre + 5] = struct.pack('<i', rel)


def main(inject=False):
    e = Inner(SRC)
    d = bytearray(e.outer)
    base = e.base
    fo = e.fo

    # ---- 0) 网页版本号 v4.14 -> v4.15（和插件版本对齐成 4.x）----
    voff = base + fo(0xD1408)
    assert bytes(d[voff:voff + 5]) == b'v4.14', d[voff:voff + 5]
    d[voff:voff + 5] = b'v4.15'

    # ---- 1) 显存颜色档位 ----
    MOV0 = bytes.fromhex('41b800000000')
    MOV2 = bytes.fromhex('41b802000000')
    for a, b in [(0xD90F1, 0xD90FC), (0xD91F9, 0xD9204)]:
        fa, fb = base + fo(a), base + fo(b)
        assert bytes(d[fa:fa + 6]) == MOV0 and bytes(d[fb:fb + 6]) == MOV2
        d[fa:fa + 6] = MOV2
        d[fb:fb + 6] = MOV0

    # ---- 2) 默认值 wrapper ----
    code = build_defaults()
    off = base + fo(MY_DEFAULTS)
    assert 0xbd0 + len(code) < SAVE_ALT, len(code)
    d[off:off + len(code)] = code
    print('my_defaults: %d bytes @ %#x' % (len(code), MY_DEFAULTS))
    patch_call(d, 0x37B9A, MY_DEFAULTS, base, fo)
    patch_call(d, 0x3ABBF, MY_DEFAULTS, base, fo)

    # ---- 3) save_alt ----
    code2 = build_save_alt()
    off2 = base + fo(SAVE_ALT)
    d[off2:off2 + len(code2)] = code2
    print('save_alt:    %d bytes @ %#x' % (len(code2), SAVE_ALT))
    patch_call(d, 0x37D05, SAVE_ALT, base, fo)

    open(DST, 'wb').write(d)
    print('out:', DST, len(d), 'md5', hashlib.md5(d).hexdigest())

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
