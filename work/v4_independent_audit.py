from pathlib import Path
import csv,struct,zlib,hashlib,zipfile,io,json
from cryptography.hazmat.primitives.asymmetric import rsa,padding
from cryptography.hazmat.primitives import hashes
from cryptography.exceptions import InvalidSignature
out=Path('outputs/韩文离线候选');op=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin');orig=op.read_bytes();p=out/'n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED';b=p.read_bytes();base=447640;rows=list(csv.DictReader(Path('outputs/container_entries.csv').open(encoding='utf-8-sig')));entries=[];sizes={0:0,1:0}
for r in rows:
 pos=int(r['entry_offset']);o,n=struct.unpack_from('<II',b,pos+4);o+=base;old_o=int(r['absolute_offset']);old_n=int(r['packed_size']);packed=b[o:o+n];z=zipfile.ZipFile(io.BytesIO(packed));info=z.infolist();assert len(info)==1;data=z.read(info[0]);assert zlib.crc32(data)==struct.unpack_from('<I',b,o+n)[0];sizes[int(r['type'])!=0]+=len(data);entries.append({'entry_offset':pos,'resource_name':r['name'],'packed_data_unchanged':packed==orig[old_o:old_o+old_n],'unpacked_size':len(data)})
changed=[r for r in entries if not r['packed_data_unchanged']];assert len(changed)==1 and changed[0]['resource_name']=='/system/font/MiSansW_Regular.ttf'
boff,bsize=struct.unpack_from('<II',b,76);assert zlib.crc32(b[boff:boff+bsize])==struct.unpack_from('<I',b,boff+bsize)[0]
assert zlib.crc32(b[base:498536])==struct.unpack_from('<I',b,498536)[0];assert zlib.crc32(b[base:-264])==struct.unpack_from('<I',b,len(b)-264)[0]
assert struct.unpack_from('<II',b,base+72)==(sizes[1],sizes[0]);assert struct.unpack_from('<I',b,88)[0]==len(b)-264-base
modoff=92+124176;assert b[92:modoff]==orig[92:modoff] and b[modoff+512:447636]==orig[modoff+512:447636]
for label,bb,valid in [('embedded_local_public_key',b,True),('original_public_key',orig,False)]:
 n=int(bb[modoff:modoff+512],16);pub=rsa.RSAPublicNumbers(65537,n).public_key()
 try:pub.verify(b[-260:-4],b[:-260],padding.PKCS1v15(),hashes.SHA256());result=True
 except InvalidSignature:result=False
 assert result==valid,(label,result)
r={'status':'V4_OFFLINE_CHAIN_PARTIAL_PASS_DEVICE_UNVERIFIED','file':p.name,'sha256':hashlib.sha256(b).hexdigest(),'size':len(b),'increase':len(b)-len(orig),'zip_and_external_crc_entries_pass':len(entries),'directory_crc_pass':True,'bootstrap_crc_pass':True,'inner_container_crc_pass':True,'header_raw_sizes_pass':True,'header_inner_length_pass':True,'changed_unpacked_resource_count':1,'other_396_packed_entries_unchanged':True,'ap_and_resident_bl_resources_unchanged':True,'nfc_resource_unchanged':True,'bootstrap_only_public_modulus_modified':True,'local_signature_pass':True,'original_signature_pass':False,'stock_watch_live_validation':False,'free_storage':'UNKNOWN_USER_DID_NOT_FIND_DISPLAY','recovery_validation':False,'flash_approval':False,'safe_to_flash':False}
(out/'v4独立复核.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(r))
# Requirement-level completion ledger, deliberately not equating offline checks with physical-device results.
ledger={'objective':'可刷写、含韩文字体并保留国行中文/NFC/米家功能的固件','status':'ACTIVE_NOT_COMPLETE','requirements':[{'requirement':'韩文预组音节覆盖与原中文字形保留','evidence':'字体紧凑增补验证.json;紧凑韩文字形全量渲染验证.json','result':'DESKTOP_PASS_DEVICE_RENDERING_PENDING'},{'requirement':'封包完整性与升级执行路径','evidence':'v4独立复核.json;升级验签函数隔离仿真.json;前级加载路径隔离仿真.json','result':'SELECTED_OFFLINE_PATHS_PASS_FULL_DEVICE_TRUST_PENDING'},{'requirement':'保留中国地区及NFC/米家行为','evidence':'其他396条目压缩字节相同，包括AP、BL和NFC更新资源','result':'STATIC_PRESERVATION_PASS_DEVICE_BEHAVIOR_PENDING'},{'requirement':'目标设备容量与加载内存足够','evidence':'用户未找到容量信息；静态驱动几何来自硬件查询','result':'NOT_VERIFIED'},{'requirement':'备份和原厂恢复可执行','evidence':'只有原固件文件副本与哈希','result':'NOT_VERIFIED_DEVICE_BACKUP_OR_RECOVERY'},{'requirement':'用户批准后实际刷写与功能验收','evidence':'未发出刷写命令','result':'NOT_AUTHORIZED_OR_EXECUTED'}]}
(out/'目标完成条件审计.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding='utf8')
