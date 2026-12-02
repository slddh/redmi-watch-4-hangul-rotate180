from pathlib import Path
import csv,struct,json,zipfile,io,collections
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();rows=list(csv.DictReader(Path('outputs/container_entries.csv').open(encoding='utf-8-sig')));sz=[];fw=0
for r in rows:
 n=struct.unpack_from('<I',b,int(r['absolute_offset'])+22)[0]
 if int(r['type'])==0:sz.append((n,r['name']))
 else:fw+=n
sz.sort(reverse=True);target=struct.unpack_from('<I',b,68)[0]
print('FW',fw,'OUTER68',target,'TOP',json.dumps(sz[:8]));print('FW_PLUS_MAX',fw+sz[0][0], 'MATCH',fw+sz[0][0]==target)
