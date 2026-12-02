from pathlib import Path
import re,json,struct,collections
b=Path('work/vela_ap.bin').read_bytes();ss=[{'offset':1288000+m.start(),'text':m.group().decode()} for m in re.finditer(rb'[\x20-\x7e]{5,}',b[1288000:1289400])];print(json.dumps(ss));Path('work/partition_context_strings.json').write_text(json.dumps(ss),encoding='utf8')
