from pathlib import Path
import sys,json
sys.path.insert(0,'work/analysis_deps');from capstone import *
b=Path('work/vela_bl.bin').read_bytes();md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.detail=True;md.skipdata=True;calls=[]
for i in md.disasm(b,0):
 if i.id and i.mnemonic in ['bl','b.w'] and i.operands and i.operands[0].type==CS_OP_IMM and i.operands[0].imm==0x5f8b8:calls.append(i.address)
print('CALLERS',[hex(x) for x in calls]);lines=[]
for p in calls:
 for i in md.disasm(b[max(0,p-220):p+300],max(0,p-220)):lines.append(f'{i.address:08x} {i.mnemonic:9} {i.op_str}')
Path('work/bl_loader_callers.txt').write_text('\n'.join(lines),encoding='utf8');print('\n'.join(lines))
