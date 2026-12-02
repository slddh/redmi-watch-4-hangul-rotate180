from pathlib import Path
import sys,struct,json
sys.path.insert(0,'work/analysis_deps');from capstone import *
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()[92:447636]
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS|CS_MODE_LITTLE_ENDIAN);md.skipdata=True
for i in md.disasm(b[16:128],16):print(hex(i.address),i.mnemonic,i.op_str)
# Find pc-relative instructions whose calculated target is the signing diagnostic region.
md.detail=True;hits=[]
for i in md.disasm(b,0):
 if i.id==0:continue
 if i.mnemonic in ['adr','adr.w']:
  for op in i.operands:
   if op.type==CS_OP_IMM and 123980<=op.imm<124830:hits.append({'pc':i.address,'asm':i.mnemonic+' '+i.op_str,'target':op.imm})
print('ADR_HITS',json.dumps(hits));Path('work/adr_sign_refs.json').write_text(json.dumps(hits),encoding='utf8')
