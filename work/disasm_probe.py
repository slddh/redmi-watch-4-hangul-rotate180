from pathlib import Path
import struct,re,collections,json,sys
sys.path.insert(0,'work/analysis_deps');from capstone import *
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()[92:447636]
print('FIRST_WORDS',[(hex(i),hex(struct.unpack_from('<I',b,i)[0])) for i in range(0,160,4)])
print('SIGN_AREA_STRINGS')
for m in re.finditer(rb'[\x20-\x7e]{8,}',b[123980:124830]):
 s=m.group();print(123980+m.start(),len(s),s.decode() if len(s)<150 else 'long data string, length only')
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_LITTLE_ENDIAN);print('ENTRY')
for i in md.disasm(b[16:128],16):print(hex(i.address),i.mnemonic,i.op_str)
# Candidate base voting using flash pointers landing exactly on known string starts.
strings={m.start() for m in re.finditer(rb'[\x20-\x7e]{8,}',b)}
votes=collections.Counter()
for off in range(0,len(b)-3,4):
 v=struct.unpack_from('<I',b,off)[0]
 for high in [0x2c000000,0x2c080000,0x2c0e0000,0x2c100000,0x0c000000,0x0c080000,0x08000000,0]:
  if v-high in strings:votes[high]+=1
print('BASE_VOTES',votes)
