from pathlib import Path
import struct,re,collections,json
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()[92:447636]
# Determine linked bases from references to known exact diagnostic strings.
targets=[124002,124019,124152,124176,124742,124776];bases=collections.Counter();refs=[]
for p in range(0,len(b)-3,2):
 v=struct.unpack_from('<I',b,p)[0]
 for o in targets:
  base=v-o
  if base&0xfff==0 and 0x08000000<=base<=0x40000000:bases[base]+=1;refs.append((p,o,base))
print('BASES',[(hex(k),v) for k,v in bases.most_common(10)]);print('REFS',[(hex(p),o,hex(base)) for p,o,base in refs[:30]])
