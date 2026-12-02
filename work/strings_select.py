from pathlib import Path
import json
r=json.loads(Path('work/deeper_strings.json').read_text())
for nm in ['ota_boot','ap','bl']:
 print(nm)
 for x in r[nm]:
  if nm=='ota_boot' and (x['offset']>120000 or x['offset']<70000):print(x['offset'],x['text'])
  if nm=='ap' and any(y in x['text'].lower() for y in ['signature','verify','file md5','firmware check','crc32','firmware.bin','b621_ota','head error']):print(x['offset'],x['text'])
