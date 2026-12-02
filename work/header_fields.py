from pathlib import Path
import zlib,struct,csv
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();inner=447640;end=len(b)-264
print('LEN',hex(len(b)),hex(len(b)-inner),hex(end-inner))
for i in range(0,96,4):print('outer',i,b[i:i+4].hex(),struct.unpack_from('<I',b,i)[0])
for i in range(inner,inner+80,4):print('inner',i-inner,b[i:i+4].hex(),struct.unpack_from('<I',b,i)[0])
# Checksums at known words and arbitrary plausible regions.
known={struct.unpack_from('<I',b,i)[0]:i for i in [68,72,inner+68,inner+72,inner+76,end,end+4,len(b)-8]}
starts=[0,4,68,72,76,80,84,88,92,96,inner,inner+4,inner+68,inner+72,inner+76,inner+80]
ends=[447636,inner,inner-4,end,end+4,len(b)-8,len(b)-4,len(b)]
for s in starts:
 for e in ends:
  if e<=s:continue
  c=zlib.crc32(b[s:e])&0xffffffff
  if c in known:print('CRC_MATCH',s,e,known[c],hex(c))
print('CRC_PRE_BOOT',hex(zlib.crc32(b[92:inner-4])),b[inner-4:inner].hex())
