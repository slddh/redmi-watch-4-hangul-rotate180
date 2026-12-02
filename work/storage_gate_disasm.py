from pathlib import Path
import struct,sys
sys.path.insert(0,'work/analysis_deps');from capstone import *
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()[92:447636];db=0x3bff4284;md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.detail=True;md.skipdata=True
for i in md.disasm(b[0x67e6e:0x67eee],0x67e6e):
 ann=''
 if i.id and i.mnemonic.startswith('ldr') and len(i.operands)>1 and i.operands[1].type==CS_OP_MEM and i.reg_name(i.operands[1].mem.base)=='pc':
  p=((i.address+4)&~3)+i.operands[1].mem.disp;v=struct.unpack_from('<I',b,p)[0];o=v-db;ann=f' ; literal {p:x}={v:x}'
  if 0<=o<len(b):
   s=b[o:b.find(b'\0',o)]
   if 0<len(s)<200 and all(c in range(32,127) or c in [10,13] for c in s):ann+=' '+repr(s)
 print(hex(i.address),i.mnemonic,i.op_str,ann)
print('SPACE_LITERAL',hex(struct.unpack_from('<I',b,0x67f2c)[0]))
