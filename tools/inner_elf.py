# -*- coding: utf-8 -*-
"""内嵌 ELF（真正插件）解析：段映射、节、符号、字符串搜索。"""
import struct

OUTER = r'C:\Users\Administrator\Desktop\PS5加加_v1.0.20 (1)\PS5加加_v1.0.20\PS5加加_v1.0.20.elf'
BASE = 0x1ADF0  # 内嵌 ELF 在外层文件中的偏移


class Inner:
    def __init__(self, path=OUTER, base=BASE):
        self.outer = open(path, 'rb').read()
        self.base = base
        self.d = bytearray(self.outer[base:])
        assert self.d[:4] == b'\x7fELF', '内嵌 ELF 魔数不对'
        (self.e_type, self.e_machine, self.e_version, self.e_entry,
         self.e_phoff, self.e_shoff, self.e_flags, self.e_ehsize,
         self.e_phentsize, self.e_phnum, self.e_shentsize, self.e_shnum,
         self.e_shstrndx) = struct.unpack_from('<HHIQQQIHHHHHH', self.d, 16)
        self.loads = []
        for i in range(self.e_phnum):
            o = self.e_phoff + i * self.e_phentsize
            t, fl, off, va, pa, fs, ms, al = struct.unpack_from('<IIQQQQQQ', self.d, o)
            if t == 1:
                self.loads.append(dict(offset=off, vaddr=va, filesz=fs, memsz=ms, flags=fl))
        self.secs = []
        if self.e_shnum:
            sh0 = self.e_shoff + self.e_shstrndx * self.e_shentsize
            self.shstr_off = struct.unpack_from('<Q', self.d, sh0 + 24)[0]
            for i in range(self.e_shnum):
                o = self.e_shoff + i * self.e_shentsize
                nm, ty, fl, addr, off, sz, lk, inf, al, ent = struct.unpack_from('<IIQQQQIIQQ', self.d, o)
                self.secs.append(dict(name=self._s(nm), type=ty, addr=addr, offset=off,
                                      size=sz, link=lk, entsize=ent))

    def _s(self, off):
        e = self.d.find(b'\x00', self.shstr_off + off, self.shstr_off + off + 128)
        return self.d[self.shstr_off + off:e].decode('utf-8', 'replace')

    def fo(self, va):
        for s in self.loads:
            if s['vaddr'] <= va < s['vaddr'] + s['filesz']:
                return s['offset'] + (va - s['vaddr'])
        raise KeyError('va %#x 未映射' % va)

    def read(self, va, n):
        f = self.fo(va)
        return bytes(self.d[f:f + n])

    def u32(self, va):
        return struct.unpack('<I', self.read(va, 4))[0]

    def u64(self, va):
        return struct.unpack('<Q', self.read(va, 8))[0]

    def cstr(self, va, maxlen=512):
        f = self.fo(va)
        e = self.d.find(b'\x00', f, f + maxlen)
        return bytes(self.d[f:e]).decode('utf-8', 'replace')

    def symbols(self):
        out = []
        for sec in self.secs:
            if sec['type'] != 2:
                continue
            strtab = self.secs[sec['link']]
            for i in range(0, sec['size'], 24):
                o = sec['offset'] + i
                nm, info, other, shndx, value, size = struct.unpack_from('<IBBHQQ', self.d, o)
                s = strtab['offset'] + nm
                e = self.d.find(b'\x00', s)
                name = self.d[s:e].decode('utf-8', 'replace')
                out.append(dict(name=name, value=value, size=size, shndx=shndx,
                                type=info & 0xf, bind=info >> 4))
        return out

    def find_string(self, needle):
        if isinstance(needle, str):
            needle = needle.encode()
        hits = []
        start = 0
        while True:
            i = self.d.find(needle, start)
            if i < 0:
                break
            try:
                hits.append((self.va(i), i))
            except KeyError:
                pass
            start = i + 1
        return hits

    def va(self, fo):
        for s in self.loads:
            if s['offset'] <= fo < s['offset'] + s['filesz']:
                return s['vaddr'] + (fo - s['offset'])
        raise KeyError('fo %#x 未映射' % fo)


if __name__ == '__main__':
    e = Inner()
    print('entry %#x  loads:' % e.e_entry)
    for s in e.loads:
        print('  off=%#x va=%#x filesz=%#x memsz=%#x flags=%d' %
              (s['offset'], s['vaddr'], s['filesz'], s['memsz'], s['flags']))
    print('sections:')
    for sec in e.secs:
        print('  %-20s type=%d addr=%#x off=%#x size=%#x' %
              (sec['name'], sec['type'], sec['addr'], sec['offset'], sec['size']))
    syms = e.symbols()
    print('symbols:', len(syms))
    for s in syms[:20]:
        print('  %#x %s' % (s['value'], s['name']))
