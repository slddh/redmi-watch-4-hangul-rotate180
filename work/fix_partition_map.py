from pathlib import Path
p=Path('work/ap_partition_map.py');s=p.read_text(encoding='utf-8-sig');s=s.replace("candidates.sort(reverse=True);print", "candidates=[x for x in candidates if x[1]+1288736 in vals];candidates.sort(reverse=True);print")
p=Path('work/ap_partition_map2.py');p.write_text(s,encoding='utf8')
