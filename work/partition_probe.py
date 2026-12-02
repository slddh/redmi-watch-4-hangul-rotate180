from pathlib import Path
import re,json
b=Path('work/vela_ap.bin').read_bytes();names=[]
for m in re.finditer(rb'[\x20-\x7e]{6,}',b[1288000:1291000]):
 if any(x in m.group().lower() for x in [b'nand',b'partition',b'block',b'font',b'system',b'data']):names.append({'offset':1288000+m.start(),'text':m.group().decode()})
print(json.dumps(names));Path('work/partition_name_targets.json').write_text(json.dumps(names),encoding='utf8')
