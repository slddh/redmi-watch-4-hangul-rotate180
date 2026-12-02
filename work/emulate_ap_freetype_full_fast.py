from pathlib import Path
import sys,struct,json,hashlib,collections,time
sys.path.insert(0,'work/analysis_deps')
from unicorn import *
from unicorn.arm_const import *
AP=Path('work/vela_ap.bin').read_bytes();FLASH=0x0c100000;RAM=0x1bff1c2c;DATA=0x3bff1c2c;STOP=0x10000000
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
  if o not in HOOKS:return
  name=HOOKS[o];s['calls'][name]+=1;a,b,c,d=regs();sp=u.reg_read(UC_ARM_REG_SP)
  if name=='malloc':ret(alloc(a))
  elif name=='free':free(a);ret()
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
  elif name=='assert':raise RuntimeError('Firmware font runtime assertion')
 def invalid(uc,access,address,size,value,data):s['invalid_memory']={'access':access,'address':hex(address),'pc':hex(u.reg_read(UC_ARM_REG_PC))};return False
 for off in HOOKS:u.hook_add(UC_HOOK_CODE,cb,begin=FLASH+off,end=FLASH+off)
 u.hook_add(UC_HOOK_MEM_INVALID,invalid)
 def call(addr,*args):
  u.reg_write(UC_ARM_REG_SP,0x20100000);u.reg_write(UC_ARM_REG_LR,STOP|1)
  for reg,val in zip([UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3],args):u.reg_write(reg,val)
  for i,val in enumerate(args[4:]):u.mem_write(0x20100000+i*4,struct.pack('<I',val))
  try:u.emu_start(addr|1,STOP,timeout=0,count=3000000)
  except UcError as exc:raise RuntimeError(json.dumps({'emulator_error':str(exc),'invalid_memory':s['invalid_memory'],'last_blocks':list(s['last_blocks'])}))
  assert u.reg_read(UC_ARM_REG_PC)==STOP,hex(u.reg_read(UC_ARM_REG_PC));return u.reg_read(UC_ARM_REG_R0)
 libp=0x20010000;facep=0x20010004;pathp=0x20011000;u.mem_write(pathp,b'/virtual/font.ttf\0')
 init=call(FLASH+0x2c1c7c,libp);assert init==0,init;lib=word(libp)
 face_result=call(FLASH+0x2c7b24,lib,pathp,0,facep);assert face_result==0,face_result;face=word(facep)
 from fontTools.ttLib import TTFont
 tf=TTFont(font);expected={cp:tf.getGlyphID(gn) for cp,gn in tf.getBestCmap().items()};tf.close()
 codes=([0x41,0x4e2d,0x6587] if font.name=='MiSansW_Regular.ttf' else sorted(set(range(0xac00,0xd7a4))|set(cp for cp in range(0x3130,0x3190) if cp in expected)|{0x41,0x4e2d,0x6587}))
 glyphs={f'U+{c:04X}':call(FLASH+0x2c4bb0,face,c) for c in codes}
 assert all(glyphs[f'U+{cp:04X}']==expected[cp] for cp in codes)
 raster=[];started=time.monotonic()
 print(json.dumps({'stage':'START_RASTER','font':font.name,'characters':len(codes),'sizes':4}),flush=True)
 bitmap_dir=Path('work/ap_freetype_bitmaps')/('original' if font.name=='MiSansW_Regular.ttf' else 'candidate');bitmap_dir.mkdir(parents=True,exist_ok=True)
 for size in [18,24,32,40]:
  size_ret=call(FLASH+0x2c48c8,face,0,size*64,0,0);assert size_ret==0,size_ret
  for cp in codes:
   gi=glyphs[f'U+{cp:04X}']
   if not gi:continue
   result=call(FLASH+0x2c599c,face,gi,4);assert result==0,(cp,result)
   slot=word(face+0x54);fmt=word(slot+72);assert fmt==0x62697473,hex(fmt)
   rows,width,pitch,ptr=struct.unpack('<IIiI',u.mem_read(slot+76,16));mode=bytes(u.mem_read(slot+94,1))[0];assert mode==2 or rows==0 or width==0,mode
   pixels=bytes(u.mem_read(ptr,rows*abs(pitch))) if rows else b''
   name=f'U{cp:04X}_{size}.gray'
   if cp in [0x41,0x4e2d,0x6587,0xac00,0xd55c,0xae00,0xd7a3,0x3131]:(bitmap_dir/name).write_bytes(pixels)
   metrics=struct.unpack('<8i',u.mem_read(slot+24,32))
   raster.append({'codepoint':f'U+{cp:04X}','pixel_size':size,'glyph_index':gi,'return':result,'rows':rows,'width':width,'pitch':pitch,'metrics_26_6':metrics,'bitmap_left':struct.unpack('<i',u.mem_read(slot+100,4))[0],'bitmap_top':struct.unpack('<i',u.mem_read(slot+104,4))[0],'bitmap_sha256':hashlib.sha256(pixels).hexdigest()})
   if len(raster)%1000==0:print(json.dumps({'font':font.name,'rendered':len(raster),'elapsed_seconds':round(time.monotonic()-started,1),'heap_peak':s['peak_heap']}),flush=True)
 r={'file':font.name,'sha256':hashlib.sha256(raw).hexdigest(),'FT_Init_FreeType_return':init,'FT_New_Face_return':face_result,'num_glyphs':word(face+0x10),'character_count':len(codes),'pixel_sizes':[18,24,32,40],'mapping_checked_against_font_tables':True,'rendered_count':len(raster),'elapsed_raster_seconds':round(time.monotonic()-started,3),'hooked_heap_peak_bytes':s['peak_heap'],'instruction_count':None,'hook_calls':dict(s['calls']),'glyph_raster_results':raster,'actual_freetype_code_executed':True,'desktop_freetype_not_used':True}
 print(json.dumps({k:v for k,v in r.items() if k!='glyph_raster_results'}),flush=True);return r

if __name__=='__main__':
 results=[run(p) for p in [Path('work/extracted_fonts/MiSansW_Regular.ttf'),Path('outputs/韩文离线候选/MiSansW_Regular.hangul.compact.experimental.ttf')]]
 Path('work/ap_freetype_full_hangul.json').write_text(json.dumps(results,indent=2),encoding='utf8')

