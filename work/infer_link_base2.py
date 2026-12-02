from pathlib import Path
import struct,re,collections,sys,json
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()[92:447636];ss={m.start() for m in re.finditer(rb'[\x20-\x7e]{8,}',b)};vals={struct.unpack_from('<I',b,p)[0] for p in range(0,len(b)-3,2)};vals={v for v in vals if 0xc000000<=v<0xc800000 or 0x2c000000<=v<0x2c800000 or 0x20000000<=v<0x20200000};c=collections.Counter(v-s for v in vals for s in ss if (v-s)&3==0)
print('TOP',[(hex(k),n) for k,n in c.most_common(10)])
base=c.most_common(1)[0][0];print('BASE',hex(base))
for o in [124002,124019,124152,124176,124742,124776]:print('XREF',o,[hex(m.start()) for m in re.finditer(re.escape(struct.pack('<I',base+o)),b)])
sys.path.insert(0,'work/analysis_deps');from capstone import *;md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.detail=True;md.skipdata=True;h=[]
for i in md.disasm(b,0):
 if i.id and i.mnemonic in ['add','addw','sub','subw'] and 'pc' in i.op_str:
  ops=i.operands
  if len(ops)==3 and ops[-1].type==CS_OP_IMM:
   off=ops[-1].imm;target=((i.address+4)&~3)+(-off if i.mnemonic.startswith('sub') else off)
   if 123980<=target<124830:h.append([i.address,i.mnemonic+' '+i.op_str,target])
print('PC_TARGETS',h)
