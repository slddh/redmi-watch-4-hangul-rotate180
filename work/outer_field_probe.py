from pathlib import Path
import struct,zlib,hashlib
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();target=struct.unpack_from('<I',b,68)[0]
for s,e in [(0,68),(0,72),(0,92),(4,68),(4,92),(72,92),(92,447636),(92,447640),(447640,len(b)-264),(447640,len(b)-260),(92,len(b)-260),(0,len(b)-260)]:
 for typ,f in [('crc',zlib.crc32),('adler',zlib.adler32)]:
  v=f(b[s:e])&0xffffffff
  if v==target:print('MATCH',s,e,typ,hex(v))
 print('range',s,e,'md5prefix',hashlib.md5(b[s:e]).hexdigest()[:8])
