from pathlib import Path
import sys,json,struct
sys.path.insert(0,'work/analysis_deps');from capstone import *
b=Path('work/vela_bl.bin').read_bytes();dbase=json.loads(Path('work/bl_loader_refs.json').read_text())['data_base'];md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.skipdata=True;md.detail=True
for i in md.disasm(b[0x388b0:0x38a40],0x388b0):
 ann=''
 if i.id and i.mnemonic.startswith('ldr') and len(i.operands)>1 and i.operands[1].type==CS_OP_MEM and i.reg_name(i.operands[1].mem.base)=='pc':
  lp=((i.address+4)&~3)+i.operands[1].mem.disp;v=struct.unpack_from('<I',b,lp)[0];ann=f' ; {lp:x} -> {v:x}, dataoff={v-dbase:x}'
 print(hex(i.address),i.mnemonic,i.op_str,ann)
