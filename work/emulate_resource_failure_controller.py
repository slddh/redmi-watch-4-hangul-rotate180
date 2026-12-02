from pathlib import Path
import sys,struct,json,hashlib,zlib,zipfile,io,posixpath,shlex,collections
sys.path.insert(0,'work/analysis_deps')
from unicorn import *
from unicorn.arm_const import *
CB=0x1000000;DB=0x3bff4284;STATE=0x3c017df8;STOP=CB+0xf0000
ORIG=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin');OUT=Path('outputs/韩文离线候选')
HOOKS={0x2f388:'errno',0x33064:'log',0x670e8:'persist_state',0x67148:'state_init',0x66ee0:'flash_control',0x66ab8:'reboot',0x66b20:'upgrade_target',0x66bfc:'remove_tree',0x66fc4:'copy_tree',0x4a30e:'open',0x4a020:'seek',0x4a656:'read',0x4946c:'close',0x4adca:'write',0x4b0f8:'fsync',0x4ad58:'unlink',0x3485c:'malloc',0x34848:'free',0x66f30:'mkdir',0x32f8a:'memset',0x2ee88:'memcpy',0x2f180:'strlen',0x33000:'strncpy',0x2f3ec:'dirname',0x2fdc4:'snprintf',0x38114:'unzip_shell',0x4ab84:'stat',0x2f614:'crc_update',0x5cab8:'udiv64'}

def run(path,fail_font_unzip=False):
 blob=path.read_bytes();boot=blob[92:447636];u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS);u.mem_map(CB,0x100000);u.mem_write(CB,boot);u.mem_map(0x3bff0000,0x100000);u.mem_write(DB,boot);u.mem_map(0x20000000,0x100000);u.mem_map(0x21000000,0x100000)
 u.mem_write(STATE,b'\0'*0x40);u.mem_write(STATE+8,struct.pack('<I',447640));u.mem_write(STATE+0x20,struct.pack('<I',0x20040000))
 s={'files':{b'/data/ota/b621_ota.bin':blob},'fd':{},'fd_next':3,'calls':collections.Counter(),'instructions':0,'logs':[],'allocated':{},'peak_alloc':0,'unzip_count':0,'crc_count':0,'crc_mismatches':0,'data_usage':len(blob),'system_usage':0,'peak_data':len(blob),'peak_system':0,'phase':None,'entry_results':[],'crc_pending':None,'upgrade_requests':[],'step_events':[],'font_unzip_failure_injected':False,'persisted_states':[]}
 def regs():return [u.reg_read(x) for x in [UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3]]
 def word(p):return struct.unpack('<I',u.mem_read(p,4))[0]
 def cstr(p):return bytes(u.mem_read(p,2048)).split(b'\0',1)[0]
 def ret(v=0):u.reg_write(UC_ARM_REG_R0,v&0xffffffff);u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
 def account(p,delta):
  key='data_usage' if p.startswith(b'/data/') else 'system_usage' if p.startswith(b'/system/') else None
  assert key is not None,'unexpected virtual filesystem'
  s[key]+=delta;s['peak_data']=max(s['peak_data'],s['data_usage']);s['peak_system']=max(s['peak_system'],s['system_usage'])
 def put(p,data):
  old=len(s['files'].get(p,b''));s['files'][p]=data;account(p,len(data)-old)
 def unlink(p):
  if p in s['files']:account(p,-len(s['files'][p]));del s['files'][p]
 put(b'/system/font/MiSansW_Regular.ttf',Path('work/extracted_fonts/MiSansW_Regular.ttf').read_bytes())
 def cb(uc,address,size,userdata):
  s['instructions']+=1;o=address-CB
  if o==0x671d0:s['step_events'].append({'step':u.reg_read(UC_ARM_REG_R0),'progress':u.reg_read(UC_ARM_REG_R1)})
  if o==0x679c6:
   eq=u.reg_read(UC_ARM_REG_R3)==u.reg_read(UC_ARM_REG_R6);s['crc_count']+=1;s['crc_mismatches']+=not eq
  if o not in HOOKS:return
  name=HOOKS[o];s['calls'][name]+=1;a,b,c,d=regs();sp=u.reg_read(UC_ARM_REG_SP)
  if name=='errno':ret(0x20000000)
  elif name=='log':s['logs'].append(cstr(b).decode('ascii',errors='replace'));ret()
  elif name=='persist_state':s['persisted_states'].append(bytes(u.mem_read(STATE+4,28)).hex());ret()
  elif name in ['state_init','flash_control','reboot','mkdir','fsync']:ret()
  elif name=='upgrade_target':s['upgrade_requests'].append({'path':cstr(a).decode('utf8'),'type':bytes(u.mem_read(b,1))[0],'mocked_result':1});ret(1)
  elif name=='remove_tree':
   root=cstr(a).rstrip(b'/')
   for p in list(s['files']):
    if p==root or p.startswith(root+b'/'):unlink(p)
   ret(0)
  elif name=='copy_tree':
   source=cstr(a).rstrip(b'/');dest=cstr(b).rstrip(b'/')
   for p,data in list(s['files'].items()):
    if p.startswith(source+b'/'):put(dest+p[len(source):],bytes(data))
   ret(1)
  elif name=='close':s['fd'].pop(a,None);ret()
  elif name=='open':
   p=cstr(a)
   if b==1:
    if p not in s['files']:ret(-1);return
   elif b==0x27:put(p,bytearray())
   else:raise ValueError('unexpected virtual open flags')
   fd=s['fd_next'];s['fd_next']+=1;s['fd'][fd]=[p,0];ret(fd)
  elif name=='seek':
   p,pos=s['fd'][a];off=(d<<32)|c
   if off&(1<<63):off-=1<<64
   w=word(sp);q=(0 if w==0 else pos if w==1 else len(s['files'][p]))+off;s['fd'][a][1]=q;ret(q);u.reg_write(UC_ARM_REG_R1,0)
  elif name=='read':
   p,q=s['fd'][a];data=bytes(s['files'][p][q:q+c]);u.mem_write(b,data);s['fd'][a][1]+=len(data);ret(len(data))
  elif name=='write':
   p,q=s['fd'][a];data=bytes(u.mem_read(b,c));f=s['files'][p];assert isinstance(f,bytearray);old=len(f)
   if q+c>old:f.extend(b'\0'*(q+c-old))
   f[q:q+c]=data;account(p,len(f)-old);s['fd'][a][1]+=c;ret(c)
  elif name=='unlink':unlink(cstr(a));ret()
  elif name=='malloc':
   ptr=0x21000000
   while any(ptr<p+n and p<ptr+a for p,n in s['allocated'].items()):ptr+=0x20000
   assert ptr+a<=0x21100000
   s['allocated'][ptr]=a;s['peak_alloc']=max(s['peak_alloc'],sum(s['allocated'].values()));ret(ptr)
  elif name=='free':s['allocated'].pop(a,None);ret()
  elif name=='memset':u.mem_write(a,bytes([b&255])*c);ret(a)
  elif name=='memcpy':u.mem_write(a,bytes(u.mem_read(b,c)));ret(a)
  elif name=='strlen':ret(len(cstr(a)))
  elif name=='strncpy':
   raw=cstr(b)[:c];u.mem_write(a,raw+b'\0'*(c-len(raw)));ret(a)
  elif name=='dirname':
   raw=cstr(a);parent=raw.rsplit(b'/',1)[0] if b'/' in raw else b'.';parent=parent or b'/';u.mem_write(a,parent+b'\0');ret(a)
  elif name=='snprintf':
   fmt=cstr(c)
   if fmt==b'unzip -o %s -d %s':raw=fmt%(cstr(d),cstr(word(sp)))
   else:raise ValueError('unexpected virtual snprintf format')
   u.mem_write(a,raw[:b-1]+b'\0');ret(len(raw))
  elif name=='unzip_shell':
   raw=cstr(a);prefix=b'unzip -o ';assert raw.startswith(prefix);archive,dest=raw[len(prefix):].split(b' -d ',1);z=zipfile.ZipFile(io.BytesIO(s['files'][archive]));infos=z.infolist();assert len(infos)==1
   zi=infos[0];filename=zi.filename.encode('utf8');assert b'/' not in filename and b'\\' not in filename
   target=dest.rstrip(b'/')+b'/'+filename
   if fail_font_unzip and target==b'/system/font/MiSansW_Regular.ttf':s['font_unzip_failure_injected']=True;ret(1);return
   data=z.read(zi);put(target,data);s['unzip_count']+=1;s['entry_results'].append({'phase':s['phase'],'path_utf8':target.decode('utf8'),'size':len(data),'sha256':hashlib.sha256(data).hexdigest()});ret(0)
  elif name=='stat':
   p=cstr(a)
   if p in s['files']:u.mem_write(b+24,struct.pack('<I',len(s['files'][p])));ret(0)
   else:ret(-1)
  elif name=='crc_update':ret(zlib.crc32(bytes(u.mem_read(a,b)),c^0xffffffff)^0xffffffff)
  elif name=='udiv64':
   dividend=(b<<32)|a;divisor=(d<<32)|c;q=dividend//divisor;ret(q);u.reg_write(UC_ARM_REG_R1,q>>32)
 u.hook_add(UC_HOOK_CODE,cb)

 # Inject a virtual persistent state for the resource phase; earlier signature, space and firmware phases are outside this test.
 u.mem_write(STATE+0x12,struct.pack('<H',0xf6));u.mem_write(STATE+0x14,b'\x05')
 for i in range(8):u.mem_write(0x20040000+i*0x90,bytes([i]))
 s['phase']='resources';u.reg_write(UC_ARM_REG_SP,0x20030000);u.reg_write(UC_ARM_REG_LR,STOP|1);u.emu_start(CB+0x67cb9,STOP,timeout=0,count=5000000)
 assert u.reg_read(UC_ARM_REG_PC)==STOP,hex(u.reg_read(UC_ARM_REG_PC))
 font=s['files'].get(b'/system/font/MiSansW_Regular.ttf')
 return {'file':path.name,'font_unzip_failure_requested':fail_font_unzip,'font_unzip_failure_injected':s['font_unzip_failure_injected'],'main_function_return':u.reg_read(UC_ARM_REG_R0),'success_log':any('ota update success' in x for x in s['logs']),'failure_log':any('ota update failed' in x for x in s['logs']),'rollback_log':any('ota_upgrade_rollback start' in x for x in s['logs']),'mocked_component_rollback_requests':s['upgrade_requests'],'final_font_present':font is not None,'final_font_sha256':None if font is None else hashlib.sha256(font).hexdigest(),'package_still_in_virtual_data':b'/data/ota/b621_ota.bin' in s['files'],'unzip_count':s['unzip_count'],'crc_comparisons':s['crc_count'],'step_transitions':[x for x in s['step_events'] if x['progress']==0],'instructions':s['instructions'],'hook_calls':dict(s['calls'])}

p=OUT/'n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED';results=[run(p,False),run(p,True)]
assert results[0]['success_log'] and not results[0]['failure_log'] and results[0]['final_font_sha256']=='ffdee5f5b455f4f9bca5934fb591bf8c8052a03da15df5c14e9890f3830de882'
assert results[1]['failure_log'] and results[1]['rollback_log'] and not results[1]['final_font_present'] and results[1]['font_unzip_failure_injected']
report={'scope':'Actual OTA outer controller at 0x67cb8, starting from an injected virtual persisted resource-stage state (step 5, prior component completion mask 0xf6). Actual progress/step state transitions and resource unpack/CRC instructions execute.','hardware_component_callbacks':'All component upgrade/rollback requests are mocked as successful; no physical flash accessed.','limitations':['Earlier signature/space/firmware phases and real persisted-state initialization are not executed in this test','No power-loss, NAND, actual components, hardware recovery or notification behavior simulated','Remove/copy-tree primitives and desktop unzip are virtual replacements','A return value of 1 from this outer function does not distinguish success from failure; actual branch logs and state transitions are inspected'],'results':results}
(OUT/'资源失败与组件回滚控制流程验证.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(report,ensure_ascii=False))
