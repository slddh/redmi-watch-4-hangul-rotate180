from pathlib import Path
import sys,struct
sys.path.insert(0,'work/analysis_deps')
from capstone import *
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()[92:447636];db=0x3bff4284;md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.detail=True;md.skipdata=True
lines=[]
for ins in md.disasm(b[0x67c30:0x68500],0x67c30):
 ann=''
 if ins.id and ins.mnemonic.startswith('ldr') and len(ins.operands)>1 and ins.operands[1].type==CS_OP_MEM and ins.reg_name(ins.operands[1].mem.base)=='pc':
  p=((ins.address+4)&~3)+ins.operands[1].mem.disp
  if p+4<=len(b):
   v=struct.unpack_from('<I',b,p)[0];o=v-db;ann=f' ; literal[{p:x}]={v:x}'
   if 0<=o<len(b):
    s=b[o:b.find(b'\0',o)]
    if 0<len(s)<220 and all(c in range(32,127) or c in [10,13] for c in s):ann+=' '+repr(s)
 lines.append(f'{ins.address:08x} {ins.mnemonic:10} {ins.op_str}{ann}')
Path('work/ota_space_and_install_disasm.txt').write_text('\n'.join(lines),encoding='utf8')
print('\n'.join(lines[:280]))
