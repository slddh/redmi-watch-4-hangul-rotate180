from pathlib import Path
import json,struct
b=Path('work/vela_bl.bin').read_bytes();base=0x3bff4648;o=0x1b7e0;r=[]
for i in range(0,0x80,4):
 v=struct.unpack_from('<I',b,o+i)[0];row={'offset':i,'value':hex(v)};p=v-base
 if 0<=p<len(b):
  t=b[p:b.find(b'\0',p)]
  if t and len(t)<100 and all(c in range(32,127) for c in t):row['string']=t.decode()
 r.append(row)
print(json.dumps(r,indent=2));Path('work/bl_boot_config.json').write_text(json.dumps(r,indent=2),encoding='utf8')
