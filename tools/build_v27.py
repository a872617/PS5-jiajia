# -*- coding: utf-8 -*-
"""jj27：分母 16G + 合计判色。相对 v26 的关键修正：

根因（v24/v25/v26 完整传输后均重启 SceShellUI）：
  内嵌 ELF e_type=3 (PIE)，PLM 映射到非零基址；v26 桩里用绝对地址
  (mov rax,imm) 访问全局/槽位/色表，运行时基址偏移后指向错误地址，触发写异常。
  原插件全程 RIP 相对寻址。

v27 全部改为 RIP 相对：
  - 全局 g_ram=0x3E154, g_vram=0x3E15C（作者 state 内空闲 dword，RWE）
  - 桩代码落在作者已验证「无调用者」的死方法体 0xC63..0xE7F（代码段 RWE）
  - 判色共享子程序 H：ecx 入参 -> r8d 出桶 0/1/2
  - 合计=内存已用+显存已用；<=8 绿，(8,12] 黄，>12 红；两条共用合计色
  - S3 不再手动写色表/槽位，交回原 back-target 广播五个槽
"""
import struct, hashlib
from keystone import Ks, KS_ARCH_X86, KS_MODE_64

SRC = 'PS5加加_v4.37_base.elf'
DST = 'PS5加加_v4.37_jj27.elf'
OUTER_BASE = 0x1ADF0

def fo(va):
    if va < 0x3e200:
        return 0x4000 + va
    if 0x40000 <= va < 0x70150:
        return 0x44000 + (va - 0x40000)
    if 0xCF000 <= va < 0xDFE90:
        return 0x78210 + (va - 0xCF000)
    raise KeyError(hex(va))

G_RAM = 0x3E154
G_VRAM = 0x3E15C
DEAD = 0xC63          # 无调用者死方法体起点（live: my_defaults 0xBD0..0xC62, save_alt 0xE80..0xE9E）
DEAD_END = 0xE80

ks = Ks(KS_ARCH_X86, KS_MODE_64)

class Buf:
    def __init__(self, addr):
        self.addr = addr
        self.out = bytearray()
    def here(self):
        return self.addr + len(self.out)
    def asm(self, text):
        enc, _ = ks.asm(text, addr=self.here())
        self.out += bytes(enc)
        return self
    def lea_rax(self, target):
        a = self.here()
        disp = target - (a + 7)
        self.out += b'\x48\x8d\x05' + struct.pack('<i', disp)
        return self
    def store_ecx(self):       # mov [rax], ecx
        self.out += b'\x89\x08'
        return self
    def load_edx(self):        # mov edx, [rax]
        self.out += b'\x8b\x10'
        return self
    def call(self, target):
        a = self.here()
        self.out += b'\xe8' + struct.pack('<i', target - (a + 5))
        return self
    def jmp(self, target):
        a = self.here()
        self.out += b'\xe9' + struct.pack('<i', target - (a + 5))
        return self

def main():
    d = bytearray(open(SRC, 'rb').read())
    assert len(d) == 935712, len(d)

    # ---- 组装 H 先，确定地址 ----
    h = Buf(DEAD)
    h.asm('''
        cmp  ecx, 8
        jg   H1
        mov  r8d, 0
        ret
    H1:
        cmp  ecx, 0xc
        jg   H2
        mov  r8d, 1
        ret
    H2:
        mov  r8d, 2
        ret
    ''')
    H = DEAD
    print('H @ %#x %d bytes' % (H, len(h.out)))
    addr = DEAD + len(h.out)

    # S1: 内存 stage1。存 g_ram=ecx；合计=ecx+g_vram；H；回 0xD8F71
    s1 = Buf(addr)
    s1.lea_rax(G_RAM).store_ecx().lea_rax(G_VRAM).load_edx()\
     .asm('add ecx, edx').call(H).jmp(0xD8F71)
    S1 = addr; addr += len(s1.out)
    print('S1 @ %#x %d bytes' % (S1, len(s1.out)))

    # S2: 内存 stage2。合计=ecx+g_vram；H；回 0xD9055
    s2 = Buf(addr)
    s2.lea_rax(G_VRAM).load_edx().asm('add ecx, edx').call(H).jmp(0xD9055)
    S2 = addr; addr += len(s2.out)
    print('S2 @ %#x %d bytes' % (S2, len(s2.out)))

    # S3: 显存 stage1。存 g_vram=ecx；合计=ecx+g_ram；H；回 0xD9111（原广播五槽）
    s3 = Buf(addr)
    s3.lea_rax(G_VRAM).store_ecx().lea_rax(G_RAM).load_edx()\
     .asm('add edx, ecx').asm('mov ecx, edx').call(H).jmp(0xD9111)
    S3 = addr; addr += len(s3.out)
    print('S3 @ %#x %d bytes' % (S3, len(s3.out)))

    # S4: 显存 stage2。合计=ecx+g_ram；H；回 0xD9219
    s4 = Buf(addr)
    s4.lea_rax(G_RAM).load_edx().asm('add ecx, edx').call(H).jmp(0xD9219)
    S4 = addr; addr += len(s4.out)
    print('S4 @ %#x %d bytes' % (S4, len(s4.out)))
    print('dead used %#x..%#x (end %#x)' % (DEAD, addr, DEAD_END))
    assert addr <= DEAD_END, 'stub overflow into save_alt'

    # 写入桩代码（先断言死方法体，避免覆盖 live 函数）
    def write(buf, va):
        off = OUTER_BASE + fo(va)
        d[off:off + len(buf.out)] = buf.out
    write(h, H); write(s1, S1); write(s2, S2); write(s3, S3); write(s4, S4)

    # ---- 四处重定向：原 6 字节 mov r8d,2 -> 5 字节 E9 jmp ----
    PATCH = [(0xD8F51, S1), (0xD9035, S2), (0xD90F1, S3), (0xD91F9, S4)]
    for site, target in PATCH:
        off = OUTER_BASE + fo(site)
        orig = bytes(d[off:off + 6])
        assert orig == b'\x41\xb8\x02\x00\x00\x00', (hex(site), orig.hex())
        d[off:off + 5] = b'\xe9' + struct.pack('<i', target - (site + 5))
        print('patch %#x -> %#x' % (site, target))

    # ---- 显存分母 2.3G -> 16G ----
    vfmt = 0xD97D0
    off = OUTER_BASE + fo(vfmt)
    old = bytes(d[off:off + 11])
    assert old.startswith(b'%.1fG/2.3G\x00'), old
    slash = d.index(b'/', off, off + 11)
    d[slash + 1:slash + 4] = b'16G'
    d[slash + 4] = 0x00
    assert bytes(d[off:off + 11]).split(b'\x00')[0] == b'%.1fG/16G'

    open(DST, 'wb').write(d)
    print('out:', DST, len(d), 'md5', hashlib.md5(d).hexdigest().upper())

if __name__ == '__main__':
    main()
