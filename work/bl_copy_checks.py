from pathlib import Path
import sys,struct,json
sys.path.insert(0,'work/analysis_deps');from capstone import *
b=Path('work/vela_bl.bin').read_bytes();base=json.loads(Path('work/bl_loader_refs.json').read_text())['data_base'];md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.skipdata=True;md.detail=True;lines=[]
for s,e in [(0x38c8a,0x38ef0),(0x38ef0,0x38f60)]:
 for i in md.disasm(b[s:e],s):
  ann=''
  if i.id and i.mnemonic.startswith('ldr') and len(i.operands)>=2:
   op=i.operands[1]
   if op.type==CS_OP_MEM and i.reg_name(op.mem.base)=='pc':
    lp=((i.address+4)&~3)+op.mem.disp
    if 0<=lp<len(b)-4:
     v=struct.unpack_from('<I',b,lp)[0];ann=f' ; literal[{lp:x}]={v:x}';o=v-base
     if 0<=o<len(b):
      txt=b[o:b.find(b'\0',o)]
      if txt and all(c in range(32,127) or c in [10,13] for c in txt):ann+=' '+repr(txt[:160])
  lines.append(f'{i.address:08x} {i.mnemonic:9} {i.op_str}'+ann)
Path('work/bl_copy_checks_annotated.txt').write_text('\n'.join(lines),encoding='utf8');print('\n'.join(lines))
