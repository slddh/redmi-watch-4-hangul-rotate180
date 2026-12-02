from pathlib import Path
import sys,json,struct
sys.path.insert(0,'work/analysis_deps');from capstone import *
b=Path('work/vela_ap.bin').read_bytes();md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.skipdata=True
for s,e in [(0x20adb0,0x20ae60),(0x4bb7d0,0x4bb8b0)]:
 print('SECTION',hex(s))
 for i in md.disasm(b[s:e],s):print(hex(i.address),i.mnemonic,i.op_str)
