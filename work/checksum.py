from pathlib import Path
import csv,struct,zlib,json
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();rows=list(csv.DictReader(Path('outputs/container_entries.csv').open(encoding='utf-8-sig')))
gaps=[];n=0
for r in rows:
 o=int(r['absolute_offset']);s=int(r['packed_size']);tail=b[o+s:o+s+4];crc=zlib.crc32(b[o:o+s])&0xffffffff
 if tail==struct.pack('<I',crc):n+=1
 if len(gaps)<5:gaps.append({'name':r['name'],'after4':tail.hex(),'crc32':hex(crc)})
print('MATCHED_PER_ENTRY_CRC',n,'of',len(rows));print(gaps);print('LAST12',b[-12:].hex());print('OUTER_WORDS',[(i,hex(struct.unpack_from('<I',b,i)[0])) for i in range(68,100,4)])
raw=Path('work/vela_ap.bin').read_bytes();print(raw[1361600:1363000].decode('ascii',errors='replace'))
