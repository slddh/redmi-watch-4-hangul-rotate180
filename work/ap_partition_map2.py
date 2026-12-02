from pathlib import Path
import struct,re,json
b=Path('work/vela_ap.bin').read_bytes();ss=json.loads(Path('work/partition_context_strings.json').read_text());ts=[x['offset'] for x in ss if any(z in x['text'] for z in ['initialize() failed','board_stk','board_mot','ts_icnt','ts_zinitix','ts_hynitron'])];vals={v[0] for v in struct.iter_unpack('<I',b[:len(b)//4*4]) if 0x20000000<=v[0]<0x20400000 or 0x3c000000<=v[0]<0x3dc00000};candidates=[]
for v in vals:
 base=v-ts[0];hit=[o for o in ts if base+o in vals]
 if len(hit)>=5:candidates.append((len(hit),base,hit))
candidates=[x for x in candidates if x[1]+1288736 in vals];candidates.sort(reverse=True);print('CANDIDATES',[(n,hex(base),t) for n,base,t in candidates[:5]])
if candidates:
 base=candidates[0][1];refs=[]
 for o in [1288736,1288852]:
  ps=[m.start() for m in re.finditer(re.escape(struct.pack('<I',base+o)),b)];print('CONFIG_REF',o,[hex(p) for p in ps]);refs.extend(ps)
 Path('work/ap_partition_refs.json').write_text(json.dumps({'data_base':base,'refs':refs}),encoding='utf8')
