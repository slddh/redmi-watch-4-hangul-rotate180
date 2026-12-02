from pathlib import Path
import sys,struct,json
sys.path.insert(0,'work/analysis_deps')
from unicorn import *
from unicorn.arm_const import *
BOOT=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()[92:447636]
CB=0x1000000;DB=0x3bff4284;SP=0x20010000;ST=0x20020000;CALLBACK=CB+0xf0000

def test(name,free,after=None,stat_error=False,callback=False):
 u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS);u.mem_map(CB,0x100000);u.mem_write(CB,BOOT);u.mem_map(0x3bff0000,0x100000);u.mem_write(DB,BOOT);u.mem_map(0x20000000,0x100000);u.reg_write(UC_ARM_REG_SP,SP);u.reg_write(UC_ARM_REG_R4,ST);u.mem_write(SP+0x88,struct.pack('<I',26954882));u.mem_write(ST+0x30,struct.pack('<I',CALLBACK|1 if callback else 0));s={'statfs_calls':0,'cleanup_calls':0,'outcome':None}
 def ret(v=0):u.reg_write(UC_ARM_REG_R0,v&0xffffffff);u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
 def hook(uc,address,size,data):
  o=address-CB
  if o in [0x67f44,0x67e04]:s['outcome']='ACCEPT' if o==0x67f44 else 'REJECT';u.emu_stop()
  elif o==0x4abc0:
   s['statfs_calls']+=1;ptr=u.reg_read(UC_ARM_REG_R1);n=free if s['statfs_calls']==1 or after is None else after
   u.mem_write(ptr+8,struct.pack('<I',1));u.mem_write(ptr+24,struct.pack('<I',n));ret(-1 if stat_error else 0)
  elif address==CALLBACK:s['cleanup_calls']+=1;ret()
  elif o==0x2f388:ret(0x20000000)
  elif o==0x33064:ret()
 u.hook_add(UC_HOOK_CODE,hook);u.emu_start(CB+0x67e6f,CB+0xffffe,count=10000)
 assert s['outcome'] is not None
 return {'case':name,'free_bytes_first':free,'free_bytes_second':after,'cleanup_callback_available':callback,'statfs_error_injected':stat_error,**s}
T=26954882;C=T+5*1024*1024
cases=[test('threshold_minus_1',T-1),test('threshold_exact',T),test('cleanup_margin_exact',C,callback=True),test('cleanup_margin_plus_1',C+1,callback=True),test('cleanup_recovers_enough',T-1,after=T,callback=True),test('cleanup_still_insufficient',T-1,after=T-1,callback=True),test('statfs_failure',0,stat_error=True)]
assert [x['outcome'] for x in cases]==['REJECT','ACCEPT','ACCEPT','ACCEPT','ACCEPT','REJECT','REJECT']
assert [x['cleanup_calls'] for x in cases]==[0,0,1,0,1,1,0]
r={'scope':'Execute actual unmodified OTA instructions at 0x67e6e through space decision; statfs/cleanup/log/errno are mocked. No hardware.','threshold_bytes':T,'cleanup_trigger_at_or_below_bytes':C,'limitations':['Virtual statfs values use a 1-byte block to test exact byte boundaries; hardware block geometry unknown','Does not account for real YAFFS allocation, NAND bad blocks, system capacity or device RAM','Does not prove package generator formula'], 'results':cases}
Path('outputs/韩文离线候选/空间门槛原指令隔离验证.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(r,ensure_ascii=False))
