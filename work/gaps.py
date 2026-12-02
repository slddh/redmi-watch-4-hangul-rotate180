import csv,struct
from pathlib import Path
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();rows=list(csv.DictReader(Path('outputs/container_entries.csv').open(encoding='utf-8-sig')))
for i in range(len(rows)-1):
 r,n=rows[i:i+2];end=int(r['absolute_offset'])+int(r['packed_size'])+4
 if end!=int(n['absolute_offset']):print('GAP',i,end,int(n['absolute_offset']),int(n['absolute_offset'])-end)
