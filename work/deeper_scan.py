from pathlib import Path
import re,json,struct,hashlib
src=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()
files={'ota_boot':src[92:447636],'ap':Path('work/vela_ap.bin').read_bytes(),'bl':Path('work/vela_bl.bin').read_bytes()}
results={}
for name,b in files.items():
 strings=[{'offset':m.start(),'text':m.group().decode()[:300]} for m in re.finditer(rb'[\x20-\x7e]{6,}',b) if re.search(rb'ota|unpack|sign|verify|partition|mount|font.?cache|freetype|FT_New|font_manager|filesystem|flash.*size|resource.*size|system.*size',m.group(),re.I)]
 # Avoid unrelated key parser labels and user-data identifiers; retain program diagnostic messages only.
 strings=[r for r in strings if not re.search(r'PRIVATE KEY|AUTHKEY|macaddr|serial.?num',r['text'],re.I)]
 results[name]=strings
 print(name,len(b),'matching_strings',len(strings))
 print(json.dumps([x for x in strings if re.search(r'ota.*(crc|sign|verify|head|check|pack|version|size|rollback)|unpack|font.?cache|filesystem|mount.*(system|resource)',x['text'],re.I)][:100]))
Path('work/deeper_strings.json').write_text(json.dumps(results,indent=2),encoding='utf8')
