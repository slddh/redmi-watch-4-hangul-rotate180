from pathlib import Path
import csv,struct,zlib
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();rs=list(csv.DictReader(Path('outputs/container_entries.csv').open(encoding='utf-8-sig')));n=0
for r in rs:n+=struct.unpack_from('<I',b,int(r['absolute_offset'])+22)[0]
print('SUM_UNCOMPRESSED',n,hex(n),'TABLE_CRC',hex(zlib.crc32(b[447720:498536])))
for s,e in [(447720,498536),(447720,498540),(498540,52606023),(447640,52606023),(0,68),(72,92),(447640,447708)]: print(s,e,hex(zlib.crc32(b[s:e])))
for i in [498536,447636,52606023,52606027]:print('at',i,b[i:i+16].hex())
from fontTools.ttLib import TTFont
f=TTFont('work/korean_source/NanumGothic-Regular.ttf');c=f.getBestCmap();print('DONOR_UPM',f['head'].unitsPerEm,'DONOR_SYLLABLES',sum(x in c for x in range(0xac00,0xd7a4)),'JAMO',sum(x in c for x in range(0x1100,0x1200)),'COMPAT',sum(x in c for x in range(0x3130,0x3190)))
