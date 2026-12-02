from pathlib import Path
import csv,struct,zipfile,io
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();rs=list(csv.DictReader(Path('outputs/container_entries.csv').open(encoding='utf-8-sig')))
a=[]
for r in rs:
 p=b[int(r['absolute_offset']):int(r['absolute_offset'])+int(r['packed_size'])];z=zipfile.ZipFile(io.BytesIO(p));raw=z.infolist()[0].file_size;a.append((int(r['type']),len(p),raw,r['name']))
t=struct.unpack_from('<I',b,68)[0];print('T',t)
for typ in sorted(set(x[0] for x in a)):
 q=[x for x in a if x[0]==typ];print('TYPE',typ,'count',len(q),'pack',sum(x[1] for x in q),'raw',sum(x[2] for x in q),'maxpack',max(x[1] for x in q),'maxraw',max(x[2] for x in q))
print('largest')
for x in sorted(a,key=lambda x:x[2],reverse=True)[:12]:print(x)
