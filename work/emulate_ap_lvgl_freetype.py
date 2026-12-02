from pathlib import Path
import sys,struct,json,hashlib,collections
sys.path.insert(0,'work/analysis_deps')
from unicorn import *
from unicorn.arm_const import *
AP=Path('work/vela_ap.bin').read_bytes();FLASH=0x0c100000;RAM=0x1bff1c2c;DATA=0x3bff1c2c;STOP=0x10000000
RAMHOOKS={RAM+0x450e4:'lv_malloc',RAM+0x450f8:'lv_free',RAM+0x44d54:'lv_log',RAM+0x64884:'lv_assert'}
HOOKS={0x203880:'malloc',0x20383c:'free',0x2038ac:'realloc',0x1c8230:'getenv',0x4b983c:'open',0x4b9364:'seek',0x4b9e50:'read',0x4b6b70:'close',0x1f4108:'assert'}

def run(font):
 raw=font.read_bytes();u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
 for start in [FLASH,0x1bf00000,0x3bf00000]:u.mem_map(start,0x800000)
 u.mem_write(FLASH,AP);u.mem_write(RAM,AP);u.mem_write(DATA,AP);u.mem_map(STOP,0x1000);u.mem_map(0x20000000,0x200000);u.mem_map(0x21000000,0x2000000)
 s={'heap_next':0x21000000,'free_blocks':[],'spans':{},'alloc':{},'current_heap':0,'peak_heap':0,'calls':collections.Counter(),'fd':{},'fd_next':3,'instructions':0,'invalid_memory':None,'last_blocks':collections.deque(maxlen=12)}
 def regs():return [u.reg_read(x) for x in [UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3]]
 def word(p):return struct.unpack('<I',u.mem_read(p,4))[0]
 def cstr(p):return bytes(u.mem_read(p,1024)).split(b'\0',1)[0]
 def ret(x=0):u.reg_write(UC_ARM_REG_R0,x&0xffffffff);u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
 def alloc(n):
  assert n<0x1000000;span=max(16,(n+15)&~15)
  available=[(length,p,i) for i,(p,length) in enumerate(s['free_blocks']) if length>=span]
  if available:
   length,p,index=min(available);s['free_blocks'].pop(index)
   if length>span:s['free_blocks'].append((p+span,length-span))
  else:
   p=s['heap_next'];s['heap_next']+=span;assert s['heap_next']<=0x23000000
  s['alloc'][p]=n;s['spans'][p]=span;s['current_heap']+=n;s['peak_heap']=max(s['peak_heap'],s['current_heap']);return p
 def free(p):
  if not p:return
  assert p in s['alloc'];s['current_heap']-=s['alloc'].pop(p);s['free_blocks'].append((p,s['spans'].pop(p)));merged=[]
  for ptr,n in sorted(s['free_blocks']):
   if merged and merged[-1][0]+merged[-1][1]==ptr:merged[-1]=(merged[-1][0],merged[-1][1]+n)
   else:merged.append((ptr,n))
  s['free_blocks']=merged
 def cb(uc,address,size,data):
  o=address-FLASH
  if o not in HOOKS and address not in RAMHOOKS:return
  name=RAMHOOKS.get(address,HOOKS.get(o));s['calls'][name]+=1;a,b,c,d=regs();sp=u.reg_read(UC_ARM_REG_SP)
  if name in ['malloc','lv_malloc']:ret(alloc(a))
  elif name in ['free','lv_free']:free(a);ret()
  elif name=='realloc':
   if not b:free(a);ret(0)
   else:
    p=alloc(b)
    if a:u.mem_write(p,bytes(u.mem_read(a,min(b,s['alloc'][a]))));free(a)
    ret(p)
  elif name=='getenv':ret(0)
  elif name=='open':
   assert cstr(a)==b'/virtual/font.ttf';fd=s['fd_next'];s['fd_next']+=1;s['fd'][fd]=0;ret(fd)
  elif name=='seek':
   off=(d<<32)|c
   if off&(1<<63):off-=1<<64
   w=word(sp);q=(0 if w==0 else s['fd'][a] if w==1 else len(raw))+off;s['fd'][a]=q;ret(q);u.reg_write(UC_ARM_REG_R1,0)
  elif name=='read':
   q=s['fd'][a];data=raw[q:q+c];u.mem_write(b,data);s['fd'][a]+=len(data);ret(len(data))
  elif name=='close':s['fd'].pop(a,None);ret()
  elif name=='lv_log':ret()
  elif name in ['assert','lv_assert']:raise RuntimeError('Firmware font runtime assertion')
 def invalid(uc,access,address,size,value,data):s['invalid_memory']={'access':access,'address':hex(address),'pc':hex(u.reg_read(UC_ARM_REG_PC))};return False
 for off in HOOKS:u.hook_add(UC_HOOK_CODE,cb,begin=FLASH+off,end=FLASH+off)
 for address in RAMHOOKS:u.hook_add(UC_HOOK_CODE,cb,begin=address,end=address)
 u.hook_add(UC_HOOK_MEM_INVALID,invalid)
 def call(addr,*args):
  u.reg_write(UC_ARM_REG_SP,0x20100000);u.reg_write(UC_ARM_REG_LR,STOP|1)
  for reg,val in zip([UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3],args):u.reg_write(reg,val)
  for i,val in enumerate(args[4:]):u.mem_write(0x20100000+i*4,struct.pack('<I',val))
  try:u.emu_start(addr|1,STOP,timeout=0,count=3000000)
  except UcError as exc:raise RuntimeError(json.dumps({'emulator_error':str(exc),'invalid_memory':s['invalid_memory'],'last_blocks':list(s['last_blocks'])}))
  assert u.reg_read(UC_ARM_REG_PC)==STOP,hex(u.reg_read(UC_ARM_REG_PC));return u.reg_read(UC_ARM_REG_R0)

 pathp=0x20011000;u.mem_write(pathp,b'/virtual/font.ttf\0');u.mem_write(0x3c1c7fbc,b'\0'*24)
 init=call(RAM+0x334c0,8,8,0xc0000);assert init==1,init;tests=[]
 for size in [18,24,32,40]:
  fontp=call(RAM+0x335b8,pathp,size,0);assert fontp!=0
  for cp in [0x41,0x4e2d,0x6587,0xac00,0xd55c,0xae00,0xd7a3,0x3131]:
   gp=0x20012000;u.mem_write(gp,b'\0'*32);res=call(RAM+0x332c0,fontp,gp,cp,0);assert res==1,(cp,res)
   missing=bool(bytes(u.mem_read(gp+14,1))[0]&16);tests.append({'lvgl_line_height':struct.unpack('<H',u.mem_read(fontp+8,2))[0],'lvgl_base_line':struct.unpack('<h',u.mem_read(fontp+10,2))[0],'pixel_size':size,'codepoint':f'U+{cp:04X}','callback_return':res,'glyph_missing':missing,'dsc_hex':bytes(u.mem_read(gp,16)).hex()})
 r={'file':font.name,'sha256':hashlib.sha256(raw).hexdigest(),'firmware_lvgl_freetype_init_return':init,'cache_parameters_from_actual_call_site':{'max_faces':8,'max_sizes':8,'max_bytes':0xc0000,'caller_raw_offset':'0x2d9d0'},'glyph_callback_results':tests,'hooked_allocation_peak_bytes':s['peak_heap'],'hook_calls':dict(s['calls'])}
 print(json.dumps({k:v for k,v in r.items() if k!='glyph_callback_results'}),flush=True);return r

results=[run(p) for p in [Path('work/extracted_fonts/MiSansW_Regular.ttf'),Path('outputs/韩文离线候选/MiSansW_Regular.hangul.compact.experimental.ttf')]]
assert all(x['glyph_missing']==(int(x['codepoint'][2:],16)>0x3000 and x['codepoint'] not in ['U+4E2D','U+6587']) for x in results[0]['glyph_callback_results'])
assert all(not x['glyph_missing'] for x in results[1]['glyph_callback_results'])
report={'scope':'Execute actual firmware LVGL FreeType init, font creation, cache and glyph descriptor callback instructions. FreeType library and rasterizer code execute from the stock AP. Only allocator, environment, file syscalls and logging/assert primitives are hooked. No physical device or GPU calls.','limits':['Selected characters and four sizes only','The two standalone font runs are not a full notification application, font-family fallback-chain integration or multi-task memory-pressure test','Original device allocator overhead, other tasks, RAM availability, GPU drawing and display composition not modeled'],'results':results}
Path('outputs/韩文离线候选/LVGL字形缓存原指令验证.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
