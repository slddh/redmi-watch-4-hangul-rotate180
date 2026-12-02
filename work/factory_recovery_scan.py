from pathlib import Path
import csv,zipfile,io,re,json,hashlib
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();r=next(r for r in csv.DictReader(Path('outputs/container_entries.csv').open(encoding='utf-8-sig')) if r['name'].endswith('/vela_factory.bin'));o,n=int(r['absolute_offset']),int(r['packed_size']);z=zipfile.ZipFile(io.BytesIO(b[o:o+n]));raw=z.read(z.infolist()[0]);Path('work/vela_factory.bin').write_bytes(raw)
matches=[{'offset':m.start(),'text':m.group().decode()} for m in re.finditer(rb'[\x20-\x7e]{7,}',raw) if re.search(rb'factory|recover|upgrade|protocol|ota|spp|backup|safe.?mode|file.*read|flash.*read|flash.*write',m.group(),re.I)]
Path('work/factory_recovery_strings.json').write_text(json.dumps(matches,indent=2),encoding='utf8');print('FACTORY',len(raw),hashlib.sha256(raw).hexdigest());print(json.dumps(matches[:140]))
