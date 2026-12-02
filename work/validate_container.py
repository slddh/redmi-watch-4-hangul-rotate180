from pathlib import Path
import csv,struct,zlib,json,hashlib,shutil
p=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin');b=p.read_bytes();rows=list(csv.DictReader(Path('outputs/container_entries.csv').open(encoding='utf-8-sig')));checks=[]
for r in rows:
 o=int(r['absolute_offset']);sz=int(r['packed_size']);v=b[o:o+sz];c={'name':r['name'],'in_bounds':o+sz<=len(b),'zip':v[:4]==b'PK\x03\x04'}
 if c['zip']:
  try:
   method=struct.unpack_from('<H',v,8)[0];crc,cs,us=struct.unpack_from('<III',v,14);nl,el=struct.unpack_from('<HH',v,26);raw=v[30+nl+el:30+nl+el+cs];raw=zlib.decompress(raw,-15) if method==8 else raw;c.update(crc_ok=(zlib.crc32(raw)&0xffffffff)==crc,size_ok=len(raw)==us)
  except Exception as e:c['error']=str(e)
 checks.append(c)
summary={'entries':len(rows),'all_in_bounds':all(c['in_bounds'] for c in checks),'zip_entries':sum(c['zip'] for c in checks),'zip_crc_pass':sum(c.get('crc_ok',False) for c in checks),'zip_size_pass':sum(c.get('size_ok',False) for c in checks),'data_start':int(rows[0]['absolute_offset']),'data_end':int(rows[-1]['absolute_offset'])+int(rows[-1]['packed_size']),'file_size':len(b),'trailing_bytes':len(b)-(int(rows[-1]['absolute_offset'])+int(rows[-1]['packed_size']))}
Path('outputs/container_validation.json').write_text(json.dumps({'summary':summary,'checks':checks},indent=2),encoding='utf8');print(summary)
backup=Path('work/original_backup')/p.name;backup.parent.mkdir(exist_ok=True);shutil.copy2(p,backup);print('BACKUP_HASH_MATCH',hashlib.sha256(backup.read_bytes()).digest()==hashlib.sha256(b).digest())
