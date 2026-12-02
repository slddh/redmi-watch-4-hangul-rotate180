from pathlib import Path
import sys,struct,hashlib,json,time
sys.path.insert(0,'work/analysis_deps')
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB,UC_MODE_MCLASS,UC_HOOK_CODE
from unicorn.arm_const import *
from cryptography.hazmat.primitives.asymmetric import rsa,padding
from cryptography.hazmat.primitives import hashes
from cryptography.exceptions import InvalidSignature
OUT=Path('outputs/韩文离线候选');ORIG=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin')
CBASE=0x1000000;DBASE=0x3bff4284;STOP=CBASE+0x100000
hooks={0x2f388:'errno',0x33064:'log',0x3485c:'malloc',0x34848:'free',0x4a30e:'open',0x4a020:'seek',0x4a656:'read',0x4946c:'close',0x4534e:'sha_init',0x45434:'sha_start',0x45b94:'sha_update',0x45ca4:'sha_finish',0x4535c:'sha_free',0x66a30:'dump',0x447ec:'rsa_init',0x468b6:'mpi_read',0x461b6:'mpi_bits',0x44814:'rsa_check',0x4503c:'rsa_verify',0x45084:'rsa_free'}
def run(p):
 blob=p.read_bytes();boot=blob[92:447636];u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS);u.mem_map(CBASE,0x100000);u.mem_write(CBASE,boot);u.mem_map(STOP,0x1000);u.mem_map(0x3bff0000,0x100000);u.mem_write(DBASE,boot);u.mem_map(0x20000000,0x100000);u.mem_map(0x21000000,0x1000000);u.reg_write(UC_ARM_REG_SP,0x20080000);u.reg_write(UC_ARM_REG_LR,STOP|1)
 state={'cursor':0,'heap':0x21000000,'sha':{},'mpi':{},'calls':{},'rsa_result':None,'hashed_bytes':0,'instructions':0,'logs':[]}
 def reg(n):return u.reg_read([UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3][n])
 def word(p):return struct.unpack('<I',u.mem_read(p,4))[0]
 def cstr(p):
  data=bytes(u.mem_read(p,1024));return data.split(b'\0',1)[0]
 def ret(x=0):u.reg_write(UC_ARM_REG_R0,x&0xffffffff);u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
 def callback(uc,address,size,user):
  state['instructions']+=1;off=address-CBASE
  if off not in hooks:return
  nm=hooks[off];state['calls'][nm]=state['calls'].get(nm,0)+1;a,b,c,d=[reg(i) for i in range(4)];sp=u.reg_read(UC_ARM_REG_SP)
  if nm=='errno':ret(0x20000000)
  elif nm=='log':state['logs'].append(cstr(b).decode('ascii',errors='replace'));ret()
  elif nm=='malloc':p=state['heap'];state['heap']+=(a+15)&~15;ret(p)
  elif nm in ['free','close','dump','rsa_free','sha_free']:ret()
  elif nm=='open':
   path=cstr(a)
   if path!=b'/data/ota/b621_ota.bin':raise RuntimeError('Unexpected virtual file access')
   state['cursor']=0;ret(3)
  elif nm=='seek':
   delta=(d<<32)|c
   if delta&(1<<63):delta-=1<<64
   whence=word(sp);state['cursor']=(0 if whence==0 else state['cursor'] if whence==1 else len(blob))+delta
   ret(state['cursor']&0xffffffff);u.reg_write(UC_ARM_REG_R1,(state['cursor']>>32)&0xffffffff)
  elif nm=='read':
   p=state['cursor'];data=blob[p:p+c];u.mem_write(b,data);state['cursor']+=len(data);ret(len(data))
  elif nm in ['sha_init','sha_start']:state['sha'][a]=hashlib.sha256();ret()
  elif nm=='sha_update':state['sha'][a].update(u.mem_read(b,c));state['hashed_bytes']+=c;ret()
  elif nm=='sha_finish':u.mem_write(b,state['sha'][a].digest());ret()
  elif nm=='rsa_init':ret()
  elif nm=='mpi_read':state['mpi'][a]=int(cstr(c),b);ret()
  elif nm=='mpi_bits':ret(state['mpi'][a].bit_length())
  elif nm=='rsa_check':
   n=state['mpi'][a+8];e=state['mpi'][a+20];rsa.RSAPublicNumbers(e,n).public_key();ret()
  elif nm=='rsa_verify':
   hashid,hashlen,hp,sigp=[word(sp+i*4) for i in range(4)];assert hashid==6 and hashlen==32
   n=state['mpi'][a+8];e=state['mpi'][a+20];key=rsa.RSAPublicNumbers(e,n).public_key();digest=bytes(u.mem_read(hp,hashlen));signature=bytes(u.mem_read(sigp,256))
   from cryptography.hazmat.primitives.asymmetric.utils import Prehashed
   try:key.verify(signature,digest,padding.PKCS1v15(),Prehashed(hashes.SHA256()));valid=True
   except InvalidSignature:valid=False
   state['rsa_result']=valid;ret(0 if valid else -1)
 u.hook_add(UC_HOOK_CODE,callback);u.emu_start(CBASE+0x67a01,STOP,timeout=15000000,count=1500000)
 pc=u.reg_read(UC_ARM_REG_PC);assert pc==STOP,f'incomplete emulation pc={pc:x}'
 return {'file':p.name,'sha256':hashlib.sha256(blob).hexdigest(),'firmware_function_return':reg(0),'rsa_pass':state['rsa_result'],'hashed_bytes':state['hashed_bytes'],'expected_signed_bytes':len(blob)-260,'instructions':state['instructions'],'hook_calls':state['calls'],'signature_log_ok':any('sign verify ok' in x for x in state['logs']),'signature_log_error':any('sign verify error' in x for x in state['logs'])}
results=[]
for p in [ORIG,OUT/'n65_1.6.161_hangul_v2.bin.SIGNATURE_INVALID_DO_NOT_FLASH',OUT/'n65_1.6.161_hangul_v3.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED',OUT/'n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED']:
 r=run(p);results.append(r);print(json.dumps(r))
assert [r['firmware_function_return'] for r in results]==[1,0,1,1]
assert all(r['hashed_bytes']==r['expected_signed_bytes'] for r in results)
report={'scope':'Execute unmodified OTA signature-check function at component offset 0x67a00 in Unicorn. Virtual file IO, allocation, logging and SHA/RSA primitives are replaced with explicit desktop hooks; actual ARM decision/control-flow instructions execute. No hardware accessed.','limitations':['Not a full-system or bootloader emulation','Cryptographic library routines are hooked, not emulated instruction-by-instruction','Does not establish stock-device trust of the modified bootstrap or a recovery path'],'results':results}
(OUT/'升级验签函数隔离仿真.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
