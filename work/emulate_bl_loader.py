from pathlib import Path
import sys,struct,zlib,json,hashlib
sys.path.insert(0,'work/analysis_deps')
from unicorn import *
from unicorn.arm_const import *
CBASE=0x1000000;DBASE=0x3bff4648;BL=Path('work/vela_bl.bin').read_bytes();OUT=Path('outputs/韩文离线候选')
# Execute package-supplied BL's real wrapper parser, loader-copy loop and readback CRC path.
# ONLY virtual file storage is writable. Peripheral operations are explicit no-op hooks.
hooks={0x30858:'log',0x3856c:'peripheral_pre',0x38668:'peripheral_post',0x2ad60:'peripheral_zero',0xaa8:'peripheral_cache',0x5f8a4:'peripheral_jump_pre',0x32684:'malloc',0x32648:'free',0x3f2f0:'open',0x3f468:'read',0x3fca4:'write',0x3ef10:'seek',0x3e280:'close',0x2cb10:'crc_update',0x2c730:'errno'}
def run(p):
 blob=p.read_bytes();u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS);u.mem_map(CBASE,0x100000);u.mem_write(CBASE,BL);u.mem_map(0x3bff0000,0x100000);u.mem_write(DBASE,BL);u.mem_map(0x20000000,0x100000);u.mem_map(0x21000000,0x100000);u.mem_map(0xc080000,0x80000)
 u.reg_write(UC_ARM_REG_SP,0x20080000);u.reg_write(UC_ARM_REG_R4,DBASE+0x1b7e0);u.reg_write(UC_ARM_REG_R7,0x20040000);u.mem_write(0x20040000+0x75,b'\x03')
 s={'files':{3:blob,4:bytearray(b'\xff'*0x80000)},'positions':{3:0,4:0},'heap':0x21000000,'calls':{},'logs':[],'instructions':0,'stopped_reason':None}
 def reg(i):return u.reg_read([UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3][i])
 def word(p):return struct.unpack('<I',u.mem_read(p,4))[0]
 def cstr(p):return bytes(u.mem_read(p,512)).split(b'\0',1)[0]
 def ret(v=0):u.reg_write(UC_ARM_REG_R0,v&0xffffffff);u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
 def cb(uc,addr,size,user):
  s['instructions']+=1;o=addr-CBASE
  if addr==0xc080010:s['stopped_reason']='jump_to_ota_entry';u.emu_stop();return
  if o in [0x38bca,0x38bd2]:s['stopped_reason']='loader_error_path';u.emu_stop();return
  if o not in hooks:return
  nm=hooks[o];s['calls'][nm]=s['calls'].get(nm,0)+1;a,b,c,d=[reg(i) for i in range(4)];sp=u.reg_read(UC_ARM_REG_SP)
  if nm=='log':s['logs'].append(cstr(b).decode('ascii',errors='replace'));ret()
  elif nm.startswith('peripheral') or nm in ['close','free']:ret()
  elif nm=='errno':ret(0x20000000)
  elif nm=='malloc':p=s['heap'];s['heap']+=(a+15)&~15;ret(p)
  elif nm=='open':
   path=cstr(a)
   if path==b'/data/ota/b621_ota.bin':fd=3
   elif path==b'/dev/flash_ota':fd=4
   else:raise RuntimeError('Unexpected virtual path')
   s['positions'][fd]=0;ret(fd)
  elif nm=='seek':
   off=(d<<32)|c
   if off&(1<<63):off-=1<<64
   w=word(sp);s['positions'][a]=(0 if w==0 else s['positions'][a] if w==1 else len(s['files'][a]))+off;ret(s['positions'][a]);u.reg_write(UC_ARM_REG_R1,0)
  elif nm=='read':
   q=s['positions'][a];data=bytes(s['files'][a][q:q+c]);u.mem_write(b,data);s['positions'][a]+=len(data);ret(len(data))
  elif nm=='write':
   assert a==4;q=s['positions'][a];data=bytes(u.mem_read(b,c));assert q+c<=0x80000;s['files'][a][q:q+c]=data;u.mem_write(0xc080000+q,data);s['positions'][a]+=c;ret(c)
  elif nm=='crc_update':ret(zlib.crc32(bytes(u.mem_read(a,b)),c^0xffffffff)^0xffffffff)
 u.hook_add(UC_HOOK_CODE,cb);u.emu_start(CBASE+0x38b7d,0x0ffffffe,timeout=15000000,count=1500000)
 assert s['stopped_reason']=='jump_to_ota_entry',s['stopped_reason']
 off,n=struct.unpack_from('<II',blob,76);flash=bytes(s['files'][4][:n]);assert flash[4:]==blob[off+4:off+n]
 return {'file':p.name,'sha256':hashlib.sha256(blob).hexdigest(),'reached_ota_entry':True,'actual_bl_wrapper_parse_executed':True,'actual_bl_copy_and_crc_decision_executed':True,'bootstrap_size':n,'ota_slot_limit_from_binary':0x80000,'readback_crc_pass':any('verify ok' in x for x in s['logs']),'virtual_flash_magic':flash[:4].hex(),'rest_of_virtual_flash_matches_bootstrap':True,'instructions':s['instructions'],'hook_calls':s['calls']}
results=[]
for p in [Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin'),OUT/'n65_1.6.161_hangul_v3.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED',OUT/'n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED']:
 r=run(p);results.append(r);print(json.dumps(r))
r={'scope':'Execute a selected package-supplied BL path starting with OTA state=3, real constant boot configuration, real wrapper parser and real copy/readback/CRC decision code, ending at OTA entry. Virtual file IO and peripheral no-op hooks only.','limitations':['BL taken from downloaded package, not read from the current watch','Boot state preconditions are supplied by emulator; preceding boot paths are not covered','Flash driver, ROM, secure-world and hardware/peripheral behaviors are not emulated','Virtual loader acceptance is NOT proof of physical-device flashability or recoverability'],'results':results};(OUT/'前级加载路径隔离仿真.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8')
