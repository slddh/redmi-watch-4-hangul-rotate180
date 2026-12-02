from pathlib import Path
import zlib,struct
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()
for s,e in [(447640,498536),(0,447636),(0,92),(0,447640),(447640,447716),(447640,447720),(0,88),(0,68)]:print(s,e,hex(zlib.crc32(b[s:e])))
# word 68 is outer header CRC over 0..68? check alternative seed conventions
for s,e in [(0,68),(72,92),(447640,447708),(447640,498536)]:
 for init in [0,0xffffffff]:
  c=zlib.crc32(b[s:e],init)&0xffffffff;print('variant',s,e,init,hex(c),hex(c^0xffffffff))
