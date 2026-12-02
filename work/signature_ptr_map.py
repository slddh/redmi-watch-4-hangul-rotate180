from pathlib import Path
import struct,re,json
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()[92:447636];vals={struct.unpack_from('<I',b,p)[0] for p in range(0,len(b)-3,2)};targets=[124002,124019,124063,124099,124152,124176,124742,124776,124900];hits=[]
for v in vals:
 if not 0x08000000<v<0x40000000:continue
 base=v-124176;present=[o for o in targets if base+o in vals]
 if len(present)>=4:hits.append({'base':base,'count':len(present),'targets':present})
hits.sort(key=lambda x:-x['count']);print(json.dumps(hits[:10]));
for h in hits[:2]:
 base=h['base'];print('BASE',hex(base))
 for t in h['targets']:print(t,[hex(m.start()) for m in re.finditer(re.escape(struct.pack('<I',base+t)),b)])
Path('work/signature_linkbase.json').write_text(json.dumps(hits[:10]),encoding='utf8')
