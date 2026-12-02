from pathlib import Path
import sys,json,struct
sys.path.insert(0,'work/analysis_deps');from capstone import *
b=Path('work/vela_bl.bin').read_bytes();r=json.loads(Path('work/bl_loader_refs.json').read_text());md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.skipdata=True
lo=391572-800;hi=391580+100
lines=[]
for i in md.disasm(b[lo:hi],lo):lines.append(f'{i.address:08x} {i.mnemonic:9} {i.op_str}')
Path('work/bl_wrapper_disassembly.txt').write_text('\n'.join(lines),encoding='utf8');print('\n'.join(lines))
