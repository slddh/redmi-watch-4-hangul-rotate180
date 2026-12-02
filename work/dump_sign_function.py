from pathlib import Path
import sys
sys.path.insert(0,'work/analysis_deps');from capstone import *
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()[92:447636];md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.skipdata=True
lines=[]
for s,e in [(0x67980,0x67d00),(0x67d00,0x67f40)]:
 for i in md.disasm(b[s:e],s):lines.append(f'{i.address:08x}  {i.mnemonic:10} {i.op_str}')
Path('work/sign_verify_disassembly.txt').write_text('\n'.join(lines),encoding='utf8');print('\n'.join(lines))
