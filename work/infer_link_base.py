from pathlib import Path
import struct,re,collections,sys,json
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()[92:447636]
strs=[m.start() for m in re.finditer(rb'\[%d\][\x20-\x7e]{6,}',b)];vals=[]
for off in range(0,len(b)-3,2):
 v=struct.unpack_from('<I',b,off)[0]
 if 0xc000000<=v<0xc800000 or 0x2c000000<=v<0x2c800000 or 0x20000000<=v<0x20200000:vals.append((off,v))
c=collections.Counter()
for off,v in vals:
 for s in strs:c[v-s]+=1
print('TOP_STRING_BASES',[(hex(k),n) for k,n in c.most_common(12)])
for base,n in c.most_common(3):
 print('BASE',hex(base))
 for s in [124002,124019,124152,124176,124742,124776]:print(s,[hex(o) for o,v in vals if v==base+s])
Path('work/ota_string_bases.json').write_text(json.dumps(c.most_common(12)),encoding='utf8')
