from pathlib import Path
import re,json
b=Path('work/vela_ap.bin').read_bytes()
for m in re.finditer(rb'[\x20-\x7e]{7,}',b):
 s=m.group()
 if any(x in s.lower() for x in [b'font/',b'font_',b'dynamic_font',b'static_font',b'font-size',b'nand_system',b'sys_partition',b'partition size']):
  if b'%' in s or b'/system' in s or b'/resource' in s or b'font_cache' in s or b'dynamic_font' in s or b'nand_system' in s: print(m.start(),s[:180].decode())
