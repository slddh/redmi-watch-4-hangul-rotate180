from pathlib import Path
import csv,struct,zlib,re,json
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();results=[]
for r in csv.DictReader(Path('outputs/container_entries.csv').open(encoding='utf-8-sig')):
 if r['name'].endswith(('vela_ap.bin','vela_bl.bin')):
  v=b[int(r['absolute_offset']):int(r['absolute_offset'])+int(r['packed_size'])];cs=struct.unpack_from('<I',v,18)[0];nl,el=struct.unpack_from('<HH',v,26);raw=zlib.decompress(v[30+nl+el:30+nl+el+cs],-15);Path('work/'+Path(r['name']).name).write_bytes(raw)
  matches=[{'offset':m.start(),'text':m.group().decode()[:250]} for m in re.finditer(rb'[\x20-\x7e]{7,}',raw) if re.search(rb'font|signature|rsa|verify|sha256|rollback|ota.*crc|crc.*ota',m.group(),re.I)]
  results.append({'name':r['name'],'size':len(raw),'matches':matches});print(r['name'],len(raw),len(matches));print(json.dumps(matches[:65]))
Path('outputs/component_evidence.json').write_text(json.dumps(results,indent=2),encoding='utf8')
print('TRAILER_PREFIX',b[-268:-236].hex())
