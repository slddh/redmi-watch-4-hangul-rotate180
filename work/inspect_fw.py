from pathlib import Path
import hashlib,struct,re,json,collections,math
p=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin'); b=p.read_bytes()
r={'path':str(p),'size':len(b),'sha256':hashlib.sha256(b).hexdigest(),'header_hex':b[:256].hex(),'tail_hex':b[-128:].hex(),'signatures':{}}
for name,s in {'zip':b'PK\x03\x04','gzip':b'\x1f\x8b\x08','xz':b'\xfd7zXZ\x00','squashfs':b'hsqs','romfs':b'-rom1fs-','elf':b'\x7fELF','ttf':b'\x00\x01\x00\x00','otf':b'OTTO','woff':b'wOFF','ttc':b'ttcf','png':b'\x89PNG\r\n\x1a\n'}.items():
 hits=[m.start() for m in re.finditer(re.escape(s),b)];r['signatures'][name]={'count':len(hits),'offsets':hits[:80]}
strings=[(m.start(),m.group().decode()) for m in re.finditer(rb'[\x20-\x7e]{6,}',b)]
filtered=[{'offset':o,'text':s[:200]} for o,s in strings if re.search(r'font|hangul|korean|\.ttf|\.bin|\.img|1\.6\.161|n65|sifli|bes|ota|signature',s,re.I)]
r['resource_strings']=filtered[:500]
Path('outputs/firmware_initial_audit.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
print(json.dumps(r,indent=2)[:24000])
