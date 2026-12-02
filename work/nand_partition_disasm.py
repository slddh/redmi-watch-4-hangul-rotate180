from pathlib import Path
import sys,json,struct
sys.path.insert(0,'work/analysis_deps');from capstone import *
b=Path('work/vela_ap.bin').read_bytes();db=json.loads(Path('work/ap_partition_refs.json').read_text())['data_base'];md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.skipdata=True;md.detail=True;lines=[]
for i in md.disasm(b[0x4daa80:0x4dac40],0x4daa80):
 ann=''
 if i.id and i.mnemonic.startswith('ldr') and len(i.operands)>1 and i.operands[1].type==CS_OP_MEM and i.reg_name(i.operands[1].mem.base)=='pc':
  p=((i.address+4)&~3)+i.operands[1].mem.disp;v=struct.unpack_from('<I',b,p)[0];ann=f' ; literal {p:x}={v:x} raw={v-db:x}'
  o=v-db
  if 0<=o<len(b):
   s=b[o:b.find(b'\0',o)]
   if 0<len(s)<120 and all(c in range(32,127) for c in s):ann+=' '+repr(s)
 lines.append(f'{i.address:08x} {i.mnemonic:9} {i.op_str}'+ann)
Path('work/nand_partition_disassembly.txt').write_text('\n'.join(lines),encoding='utf8');print('\n'.join(lines))
