from pathlib import Path
import struct,csv,zlib,hashlib,json
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();rows=list(csv.DictReader(Path('outputs/container_entries.csv').open(encoding='utf-8-sig')))
for r in rows[:3]+rows[-3:]:
 o=int(r['absolute_offset']);s=int(r['packed_size']);v=b[o:o+s];nl,el=struct.unpack_from('<HH',v,26);cs=struct.unpack_from('<I',v,18)[0];raw=zlib.decompress(v[30+nl+el:30+nl+el+cs],-15);t=struct.unpack_from('<I',b,o+s)[0]
 print(r['name'], 'tail',hex(t),'zipCRC',hex(zlib.crc32(raw)), 'packedAdler',hex(zlib.adler32(v)),'rawAdler',hex(zlib.adler32(raw)))
for start in [0,4,68,72,76,92,96,447640,447644,447708,447712,447720,498536,498540]:
 for end in [len(b),len(b)-4,len(b)-260,len(b)-264,len(b)-268,447640,447636]:
  if end>start:
   v=b[start:end]
   for n,val in [('crc',zlib.crc32(v)),('adler',zlib.adler32(v))]:
    for off in [68,72,447708,447712,len(b)-268,len(b)-264,len(b)-8]:
     if val==struct.unpack_from('<I',b,off)[0]:print('MATCH',start,end,n,off,hex(val))
print('INNER_HEAD',b[447640:447720].hex(),'TRAILER',b[-268:-252].hex(), 'SIZE',len(b))
from fontTools.ttLib import TTFont
for p in Path('work/extracted_fonts').glob('*.ttf'):
 f=TTFont(p);print(p.name,f['head'].unitsPerEm,len(f.getGlyphOrder()),'license',f['name'].getDebugName(13),'bounds',f['hhea'].ascent,f['hhea'].descent)
