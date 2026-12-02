from pathlib import Path
import re,struct,collections,json
b=Path('work/vela_bl.bin').read_bytes();patterns=[b'ota bin head error',b'ota bin crc read error',b'ota bin offset:',b'/data/ota/b621_ota.bin',b'crc error:',b'start simple unpacket'];targets=[]
for p in patterns:
 o=b.find(p)
 if o>=0:
  start=b.rfind(b'\0',max(0,o-16),o)+1;targets.append(start);print('STRING',start,b[start:b.find(b'\0',o)].decode())
vals={struct.unpack_from('<I',b,p)[0] for p in range(0,len(b)-3,2)};hits=[]
for v in vals:
 if not 0x08000000<v<0x40000000:continue
 base=v-targets[0];present=[o for o in targets if base+o in vals]
 if len(present)>=4:hits.append((len(present),base,present))
hits.sort(reverse=True);print('BASES',[(n,hex(base),ts) for n,base,ts in hits[:4]])
refs=[]
if hits:
 base=hits[0][1]
 for t in targets:
  for m in re.finditer(re.escape(struct.pack('<I',base+t)),b):refs.append({'string_offset':t,'pointer_offset':m.start(),'text':b[t:b.find(b'\0',t)].decode()})
 print(json.dumps(refs));Path('work/bl_loader_refs.json').write_text(json.dumps({'data_base':base,'refs':refs},indent=2),encoding='utf8')
