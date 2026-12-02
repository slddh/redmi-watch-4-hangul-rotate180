from pathlib import Path
import re,struct,collections,json
b=Path('work/vela_factory.bin').read_bytes();targets=[376844,376928,381584,382563,380430,380479];words={v[0] for v in struct.iter_unpack('<I',b[:len(b)//4*4]) if 0x3b000000<=v[0]<0x3e000000};scores=collections.Counter()
for v in words:
 base=v-targets[0];hits=sum(base+o in words for o in targets)
 if hits>=3:scores[base]=hits
print('BASE_CANDIDATES',[(hex(base),n) for base,n in scores.most_common(5)])
if scores:
 base=scores.most_common(1)[0][0];refs={}
 for target in targets:refs[str(target)]=[m.start() for m in re.finditer(re.escape(struct.pack('<I',base+target)),b)]
 print('REFS',json.dumps(refs));Path('work/factory_recovery_refs.json').write_text(json.dumps({'data_base':base,'refs':refs},indent=2))
for m in re.finditer(rb'[\x20-\x7e]{7,}',b[375000:385000]):
 if re.search(rb'AT\^|OTA|Partition|FCT|upload|download|spp|serial|uart|tty|file',m.group(),re.I):print(375000+m.start(),m.group().decode())
