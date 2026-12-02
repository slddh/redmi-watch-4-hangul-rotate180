from pathlib import Path
import sys,struct,json,hashlib
sys.path.insert(0,'work/analysis_deps');from unicorn import *;from unicorn.arm_const import *
b=Path('work/vela_factory.bin').read_bytes();CB=0x1d800000;DB=0x3bff2d44;STOP=0x10000000
u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS);u.mem_map(CB,0x300000);u.mem_write(CB,b);u.mem_map(0x3bf00000,0x500000);u.mem_write(DB,b);u.mem_map(0x20000000,0x100000);u.mem_map(STOP,0x1000);u.reg_write(UC_ARM_REG_SP,0x20080000);u.reg_write(UC_ARM_REG_LR,STOP|1)
s={'log_formats':[],'virtual_shell_requests':[],'instructions':0}
def cstr(p):return bytes(u.mem_read(p,512)).split(b'\0',1)[0].decode('ascii')
def ret(v=0):u.reg_write(UC_ARM_REG_R0,v);u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
def cb(uc,address,size,data):
 s['instructions']+=1;o=address-CB
 if o==0x14553c:s['log_formats'].append(cstr(u.reg_read(UC_ARM_REG_R0)));ret()
 elif o==0x12a6fc:s['virtual_shell_requests'].append(cstr(u.reg_read(UC_ARM_REG_R0)));ret()
u.hook_add(UC_HOOK_CODE,cb);u.emu_start(CB+0x146df1,STOP,count=10000);assert u.reg_read(UC_ARM_REG_PC)==STOP
assert s['virtual_shell_requests']==['reboot 1']
r={'scope':'Execute real factory image handler reached by its AT OTA command table entry, with logging and shell primitive hooks. No physical device or host shell command executed.','factory_image_sha256':hashlib.sha256(b).hexdigest(),'handler_raw_offset':'0x146df0','command_table_entry_raw_offset':'0x5e190','handler_return':u.reg_read(UC_ARM_REG_R0),**s,'conclusion':'This handler requests a reboot command; it does not implement firmware upload or a complete restore procedure.','limitations':['Shell reboot behavior is not executed; boot mode meaning and hardware transition not established by this test','Factory transport availability and package upload path not verified','An OK log and callback return are not evidence of recovery completion']}
Path('outputs/韩文离线候选/工厂升级入口隔离验证.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(r,ensure_ascii=False))
