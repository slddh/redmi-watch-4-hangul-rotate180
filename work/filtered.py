from pathlib import Path
import json
r=json.loads(Path('outputs/component_evidence.json').read_text())
for c in r:
 print(c['name'])
 for m in c['matches']:
  s=m['text']
  if any(x in s.lower() for x in ['misans','/font/','dynamic_font','static_font','ota bin','ota_','font_manager','font_cache']):print(m['offset'],s)
