from pathlib import Path
import re,struct,sys,json
sys.path.insert(0,'work/analysis_deps');from capstone import *
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()[92:447636];base=0x3c003000;md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_LITTLE_ENDIAN);refs=[]
for o in [124002,124019,124063,124099,124152,124176,124742,124776,124900]:
 for m in re.finditer(re.escape(struct.pack('<I',base+o)),b):refs.append((o,m.start()));print('REF',o,hex(m.start()))
for o,p in refs:
 if o==124176:
  print('KEY_NEIGHBOR',hex(p))
  for i in md.disasm(b[p-128:p+24],base+p-128):print(hex(i.address-base),i.mnemonic,i.op_str)
Path('work/sign_string_refs.json').write_text(json.dumps(refs),encoding='utf8')
