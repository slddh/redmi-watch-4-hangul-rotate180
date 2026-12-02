from pathlib import Path
import struct,json,collections,re
b=Path('work/vela_ap.bin').read_bytes();ss=json.loads(Path('work/partition_context_strings.json').read_text());ts=[x['offset'] for x in ss if any(z in x['text'] for z in ['initialize() failed','board_stk','board_mot','ts_icnt','ts_zinitix','ts_hynitron'])];vals={v[0] for v in struct.iter_unpack('<I',b[:len(b)//4*4]) if 0x20000000<=v[0]<0x20400000 or 0x3c000000<=v[0]<0x3dc00000};bases=[]
for v in vals:
 base=v-ts[0]
 if sum(base+t in vals for t in ts)>=8 and base+1288736 in vals:bases.append(base)
wanted={base+t for base in bases for t in ts};pos=collections.defaultdict(list)
for p in range(0,len(b)-3,4):
 v=struct.unpack_from('<I',b,p)[0]
 if v in wanted:pos[v].append(p)
rank=[]
for base in bases:
 pairs=sorted((p,t) for t in ts for p in pos[base+t]);seen=collections.Counter();left=0;best=10**8
 for right,(p,t) in enumerate(pairs):
  seen[t]+=1
  while len(seen)==len(ts):
   best=min(best,p-pairs[left][0]);lt=pairs[left][1];seen[lt]-=1
   if not seen[lt]:del seen[lt]
   left+=1
 rank.append((best,base))
rank.sort();print('RANKED',[(span,hex(base)) for span,base in rank[:10]])
if rank:
 span,base=rank[0];refs=[m.start() for m in re.finditer(re.escape(struct.pack('<I',base+1288736)),b)];print('SYSTEM_CONFIG_REFS',[hex(x) for x in refs]);print('LOG_REFS',[(t,[hex(p) for p in pos[base+t]]) for t in ts]);Path('work/ap_partition_refs.json').write_text(json.dumps({'data_base':base,'refs':refs,'literal_pool_span':span}),encoding='utf8')
