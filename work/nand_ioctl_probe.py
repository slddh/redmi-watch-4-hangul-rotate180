from pathlib import Path
import sys
sys.path.insert(0,'work/analysis_deps');from capstone import *
b=Path('work/vela_ap.bin').read_bytes();md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.skipdata=True
for i in md.disasm(b[0x20a908:0x20a980],0x20a908):print(hex(i.address),i.mnemonic,i.op_str)
