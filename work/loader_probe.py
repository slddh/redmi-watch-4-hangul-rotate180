from pathlib import Path
import re,struct,collections,json
raw=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();ota=raw[92:447636];key=ota[124176:124688]
for nm,p in [('ap','work/vela_ap.bin'),('bl','work/vela_bl.bin')]:
 b=Path(p).read_bytes();print(nm,'key_count',b.count(key),'head',b[:80].hex())
 print('PUBLIC_LIKE_HEX_STRINGS',[(m.start(),len(m.group())) for m in re.finditer(rb'[0-9a-fA-F]{512,}',b)][:20])
 if nm=='ap':
  lo=982000;hi=987000;ss=[(lo+m.start(),m.group().decode()) for m in re.finditer(rb'[\x20-\x7e]{7,}',b[lo:hi])];Path('work/ap_ota_strings.json').write_text(json.dumps(ss,indent=2),encoding='utf8');print(json.dumps(ss[-70:]))
