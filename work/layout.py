from pathlib import Path
import re,struct,zlib,json
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()
for o in [447636,447640,447700,447732,498036]:
 print(o,b[o:o+128].hex(),repr(b[o:o+128]))
print('FONT PATHS')
for m in re.finditer(rb'[\x20-\x7e]{5,}',b):
 if b'font' in m.group().lower(): print(m.start(),m.group()[:180])
