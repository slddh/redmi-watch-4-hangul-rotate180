from pathlib import Path
import csv,struct,collections,json
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();rs=list(csv.DictReader(Path('outputs/container_entries.csv').open(encoding='utf-8-sig')));groups=collections.defaultdict(lambda:{'n':0,'raw':0,'packed':0,'examples':[]})
for r in rs:
 o=int(r['absolute_offset']);n=struct.unpack_from('<I',b,o+22)[0];g=groups[r['type']];g['n']+=1;g['raw']+=n;g['packed']+=int(r['packed_size']);
 if len(g['examples'])<15:g['examples'].append(r['name'])
print(json.dumps(groups,indent=2));print('INNER_SUM',struct.unpack_from('<II',b,447640+72))
# dependency status and read-only key DER discovery (public keys only)
import importlib.util
print('TOOLS', {x:bool(importlib.util.find_spec(x)) for x in ['capstone','unicorn','freetype','cryptography']})
