from pathlib import Path
import struct,re,json,zlib,hashlib,csv
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();base=447640
rows=[]; fonts=[]; out=Path('work/extracted_fonts');out.mkdir(exist_ok=True)
for pos in range(base+80,498536,128):
 typ,n,off,size=struct.unpack_from('<HHII',b,pos);name=b[pos+12:pos+128].split(b'\0')[0].decode('ascii',errors='replace');start=base+off;v=b[start:start+size]
 row={'entry_offset':pos,'type':typ,'name':name,'relative_offset':off,'absolute_offset':start,'packed_size':size,'magic':v[:8].hex()};rows.append(row)
 if '/font/' in name:
  print('FONT ENTRY',row)
  if v[:4]==b'PK\x03\x04':
   flags,method=struct.unpack_from('<HH',v,6);crc,cs,us=struct.unpack_from('<III',v,14);nl,el=struct.unpack_from('<HH',v,26);data=v[30+nl+el:30+nl+el+cs]
   raw=zlib.decompress(data,-15) if method==8 else data
   dest=out/Path(name).name;dest.write_bytes(raw)
   row.update(unpacked_size=len(raw),zip_crc_ok=(zlib.crc32(raw)&0xffffffff)==crc,sha256=hashlib.sha256(raw).hexdigest());fonts.append(row.copy());print('FONT RESULT',row)
with Path('outputs/container_entries.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.DictWriter(f,fieldnames=['entry_offset','type','name','relative_offset','absolute_offset','packed_size','magic']);w.writeheader();w.writerows([{k:r[k] for k in w.fieldnames} for r in rows])
Path('outputs/font_resources.json').write_text(json.dumps(fonts,indent=2),encoding='utf8')
print('ROWS',len(rows),'LAST',rows[-1])
