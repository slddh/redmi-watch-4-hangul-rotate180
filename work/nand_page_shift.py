from pathlib import Path
import sys
sys.path.insert(0,'work/analysis_deps');from capstone import *
b=Path('work/vela_ap.bin').read_bytes();m=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);m.skipdata=True
for i in m.disasm(b[0x20ae54:0x20aea0],0x20ae54):print(hex(i.address),i.mnemonic,i.op_str)
