from pathlib import Path
import struct,json
b=Path('work/vela_ap.bin').read_bytes();start=1288480;end=1288976
for o in range(start,end,16):
 v=b[o:o+16];print(hex(o),v.hex(),''.join(chr(c) if 32<=c<127 else '.' for c in v))
print('SYSTEM_WORDS',[(i,hex(struct.unpack_from('<I',b,1288736+i)[0])) for i in range(-24,116,4)])
