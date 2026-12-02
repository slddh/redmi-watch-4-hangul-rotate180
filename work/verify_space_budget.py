from pathlib import Path
import json,struct,zipfile,io,hashlib
out=Path('outputs/韩文离线候选');em=json.loads((out/'资源安装原指令隔离验证.json').read_text(encoding='utf8'));rs=[]
for p in [Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin'),out/'n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED']:
 b=p.read_bytes();base=struct.unpack_from('<I',b,84)[0];count=struct.unpack_from('<H',b,base+70)[0];firmware=0;resources=0;largest=None;regular=None
 for i in range(count):
  o=base+80+i*128;typ,opt,off,n=struct.unpack_from('<HHII',b,o);path=b[o+12:o+128].split(b'\0')[0].decode('utf8');z=zipfile.ZipFile(io.BytesIO(b[base+off:base+off+n]));size=z.infolist()[0].file_size
  if opt&0x40:firmware+=size
  else:
   resources+=size
   if largest is None or n>largest['packed_bytes']:largest={'path':path,'packed_bytes':n,'raw_bytes':size}
  if path=='/system/font/MiSansW_Regular.ttf':regular={'packed_bytes':n,'raw_bytes':size}
 threshold=struct.unpack_from('<I',b,68)[0];calc=firmware+largest['packed_bytes'];ev=next(x for x in em['results'] if x['file']==p.name)
 assert calc==threshold==ev['peak_extra_data_logical_bytes'];assert ev['phases'][1]['progress_actual_bytes']==resources
 rs.append({'file':p.name,'sha256':hashlib.sha256(b).hexdigest(),'entries':count,'firmware_raw_bytes':firmware,'resource_raw_bytes':resources,'largest_resource_zip':largest,'regular_font':regular,'inferred_budget_bytes':calc,'outer_68_actual_bytes':threshold,'actual_instruction_virtual_fs_peak_extra_data_bytes':ev['peak_extra_data_logical_bytes'],'budget_match':True})
report={'inference':'Outer header +68 equals sum of raw firmware entries (opt bit0x40) plus maximum packed resource entry. It matches the virtual logical filesystem peak while executing the real unpack control flow for both original and v4.','original_package_generator_code_obtained':False,'hardware_capacity_verified':False,'important_limitations':['Logical file bytes exclude filesystem/NAND overhead and allocation rounding','Existing system files, OS mount behavior and bad blocks are not represented by an initially empty virtual filesystem','The firmware package already occupies /data when the gate runs; this is an additional free-space comparison, not the total capacity required for receipt','The unchanged largest sport_course.res resource dominates the budget; v4 font compression remains smaller'],'system_resource_raw_growth_bytes':rs[1]['resource_raw_bytes']-rs[0]['resource_raw_bytes'],'results':rs}
(out/'空间预算独立核对.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(report,ensure_ascii=False))
