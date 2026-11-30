# -*- coding: utf-8 -*-
"""ELF 映射/反汇编小工具（PS5 加加 v1.0.20）。"""
import struct

SRC = r'C:\Users\Administrator\Desktop\PS5加加_v1.0.20 (1)\PS5加加_v1.0.20\PS5加加_v1.0.20.elf'


class Elf:
    def __init__(self, path=SRC):
        self.path = path
        self.d = bytearray(open(path, 'rb').read())
        assert self.d[:4] == b'\x7fELF'
        self.is64 = self.d[4] == 2
        assert self.is64 and self.d[5] == 1  # little endian
        (self.e_type, self.e_machine, self.e_version, self.e_entry,
         self.e_phoff, self.e_shoff, self.e_flags, self.e_ehsize,
         self.e_phentsize, self.e_phnum, self.e_shentsize, self.e_shnum,
         self.e_shstrndx) = struct.unpack_from('<HHIQQQIHHHHHH', self.d, 16)
        self.loads = []
        for i in range(self.e_phnum):
            off = self.e_phoff + i * self.e_phentsize
            p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = \
                struct.unpack_from('<IIQQQQQQ', self.d, off)
            if p_type == 1:
                self.loads.append(dict(offset=p_offset, vaddr=p_vaddr,
                                       filesz=p_filesz, memsz=p_memsz,
                                       flags=p_flags))

    def fo(self, va):
        for s in self.loads:
            if s['vaddr'] <= va < s['vaddr'] + s['filesz']:
                return s['offset'] + (va - s['vaddr'])
        raise KeyError('va %#x 不在任何 PT_LOAD 文件范围内' % va)

    def va(self, fo):
        for s in self.loads:
            if s['offset'] <= fo < s['offset'] + s['filesz']:
                return s['vaddr'] + (fo - s['offset'])
        raise KeyError('fo %#x 不在任何 PT_LOAD 内' % fo)

    def read(self, va, n):
        f = self.fo(va)
        return bytes(self.d[f:f + n])

    def u32(self, va):
        return struct.unpack('<I', self.read(va, 4))[0]

    def u64(self, va):
        return struct.unpack('<Q', self.read(va, 8))[0]

    def cstr(self, va, maxlen=256):
        f = self.fo(va)
        e = self.d.find(b'\x00', f, f + maxlen)
        return bytes(self.d[f:e]).decode('utf-8', 'replace')


def dis(elf, va, n, count=None):
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True
    data = elf.read(va, n)
    out = []
    for ins in md.disasm(data, va):
        out.append('%08X  %-24s %s %s' % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str))
        if count and len(out) >= count:
            break
    return out


if __name__ == '__main__':
    e = Elf()
    print('type %#x machine %#x entry %#x' % (e.e_type, e.e_machine, e.e_entry))
    for s in e.loads:
        print('LOAD off=%#x va=%#x filesz=%#x memsz=%#x flags=%d' %
              (s['offset'], s['vaddr'], s['filesz'], s['memsz'], s['flags']))
