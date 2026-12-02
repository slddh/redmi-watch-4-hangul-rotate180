from pathlib import Path
import json,hashlib
src=Path('work/emulate_bl_loader.py').read_text(encoding='utf8').split('results=[]')[0]
start=src.index(" assert s['stopped_reason']=='jump_to_ota_entry'")
src=src[:start]+''' return {'case':p.name,'reached_ota_entry':s['stopped_reason']=='jump_to_ota_entry','stop_reason':s['stopped_reason'],'virtual_flash_write_calls':s['calls'].get('write',0),'virtual_flash_bytes_changed':sum(x!=255 for x in s['files'][4]),'readback_crc_pass':any('verify ok' in x for x in s['logs']),'crc_error_logged':any('crc error' in x for x in s['logs']),'copy_read_error_logged':any('copy rerror' in x for x in s['logs']),'instructions':s['instructions']}
'''
ns={};exec(compile(src,'offline_bl_failure_harness','exec'),ns)
base=Path('outputs/韩文离线候选/n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED').read_bytes()
d=Path('work/virtual_failure_cases');d.mkdir(exist_ok=True)
cases={ 'v4_control':base }
b=bytearray(base);b[0]^=1;cases['bad_outer_magic']=bytes(b)
b=bytearray(base);b[92+0x20000]^=1;cases['corrupt_bootstrap_crc']=bytes(b)
cases['truncated_bootstrap']=base[:92+200000]
results=[]
for name,data in cases.items():
 p=d/(name+'.virtual-only');p.write_bytes(data)
 r=ns['run'](p);results.append(r);print(json.dumps(r))
assert results[0]['reached_ota_entry']
assert all(not r['reached_ota_entry'] for r in results[1:])
report={'scope':'Offline fault injection into package-supplied BL selected OTA state=3 path. Only virtual files and memory are accessed.','source_v4_sha256':hashlib.sha256(base).hexdigest(),'results':results,'limitations':['BL is from package, not read from watch','Stop at first loader error branch; later recovery paths are not executed','Does not simulate power loss, hardware flash errors, NAND behavior, secure boot or full update','No physical device query or write was issued']}
Path('outputs/韩文离线候选/加载失败路径隔离验证.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
