from pathlib import Path
import csv,struct,zlib,zipfile,io,copy,json,hashlib
src=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin');b=src.read_bytes();base=447640;table_end=498536;data_start=498540
rows=list(csv.DictReader(Path('outputs/container_entries.csv').open(encoding='utf-8-sig')))
for r in rows:
 for k in ['entry_offset','relative_offset','absolute_offset','packed_size']:r[k]=int(r[k])
last=rows[-1];crc_pos=last['absolute_offset']+last['packed_size']+4;signature=b[crc_pos+4:-4]
assert len(signature)==256
parts={};raws={}
for r in rows:
 o=r['absolute_offset'];n=r['packed_size'];v=b[o:o+n];zf=zipfile.ZipFile(io.BytesIO(v));items=zf.infolist();assert len(items)==1;raw=zf.read(items[0]);assert zlib.crc32(raw)==struct.unpack_from('<I',b,o+n)[0];parts[r['entry_offset']]=v;raws[r['entry_offset']]=raw
assert zlib.crc32(b[base:table_end])==struct.unpack_from('<I',b,table_end)[0]
assert zlib.crc32(b[base:crc_pos])==struct.unpack_from('<I',b,crc_pos)[0]
assert zlib.crc32(b[92:base-4])==struct.unpack_from('<I',b,base-4)[0]
def pack(replacements):
 buf=bytearray(b[:data_start]);raw_sizes={0:0,1:0}
 for r in rows:
  v=replacements.get(r['entry_offset'],parts[r['entry_offset']]);raw=zipfile.ZipFile(io.BytesIO(v)).read(zipfile.ZipFile(io.BytesIO(v)).infolist()[0]);o=len(buf);struct.pack_into('<II',buf,r['entry_offset']+4,o-base,len(v));buf.extend(v);buf.extend(struct.pack('<I',zlib.crc32(raw)));raw_sizes[int(r['type'])!=0]+=len(raw)
 struct.pack_into('<II',buf,base+72,raw_sizes[1],raw_sizes[0])
 struct.pack_into('<I',buf,88,len(buf)-base)
 struct.pack_into('<I',buf,table_end,zlib.crc32(buf[base:table_end]))
 buf.extend(struct.pack('<I',zlib.crc32(buf[base:])))
 buf.extend(signature);buf.extend(b[-4:]);return bytes(buf)
assert pack({})==b,'no-op repack must be byte exact'
font=Path('outputs/韩文离线候选/MiSansW_Regular.hangul.experimental.ttf').read_bytes();name='/system/font/MiSansW_Regular.ttf';zi=copy.copy(zipfile.ZipFile(io.BytesIO(parts[next(r['entry_offset'] for r in rows if r['name']==name)])).infolist()[0]);mem=io.BytesIO()
with zipfile.ZipFile(mem,'w',compression=zi.compress_type,compresslevel=9) as z:z.writestr(zi,font)
v=pack({next(r['entry_offset'] for r in rows if r['name']==name):mem.getvalue()});checks=[]
for r in rows:
 off,n=struct.unpack_from('<II',v,r['entry_offset']+4);o=base+off;packed=v[o:o+n];z=zipfile.ZipFile(io.BytesIO(packed));raw=z.read(z.infolist()[0]);checks.append({'name':r['name'],'packed_identical_to_original':packed==parts[r['entry_offset']],'unpacked_identical_to_original':raw==raws[r['entry_offset']],'external_crc_ok':zlib.crc32(raw)==struct.unpack_from('<I',v,o+n)[0]})
cp=len(v)-264
assert len(checks)==397 and all(x['external_crc_ok'] for x in checks)
assert sum(not x['unpacked_identical_to_original'] for x in checks)==1
assert v[92:base]==b[92:base]
assert zlib.crc32(v[base:table_end])==struct.unpack_from('<I',v,table_end)[0]
assert zlib.crc32(v[base:cp])==struct.unpack_from('<I',v,cp)[0]
dest=Path('outputs/韩文离线候选/n65_1.6.161_hangul_v2.bin.SIGNATURE_INVALID_DO_NOT_FLASH');dest.write_bytes(v)
r={'status':'OFFLINE_CANDIDATE_SIGNATURE_INVALID','original_sha256':hashlib.sha256(b).hexdigest(),'candidate_sha256':hashlib.sha256(v).hexdigest(),'original_size':len(b),'candidate_size':len(v),'size_increase':len(v)-len(b),'modified_unpacked_resources':[name],'no_op_repack_byte_exact':True,'header_directory_crc_pass':True,'per_entry_zip_crc_pass':397,'per_entry_external_crc_pass':397,'inner_container_crc_pass':True,'outer_inner_length_field_updated':True,'nonfont_resources_byte_identical':True,'bootstrap_region_byte_identical':True,'signature_trailer_original_256_bytes_retained':True,'signature_validity_after_modification':'INVALID_CONFIRMED_RSA2048_SHA256','inner_fw_raw_size':struct.unpack_from('<I',v,base+72)[0],'inner_resource_raw_size':struct.unpack_from('<I',v,base+76)[0],'unknown_header_fields':'outer 68..75 retained unchanged; semantics not established','device_partition_space_verified':False,'safe_to_flash':False,'entries':checks}
Path('outputs/韩文离线候选/v2封包验证.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({k:x for k,x in r.items() if k!='entries'},ensure_ascii=True))
