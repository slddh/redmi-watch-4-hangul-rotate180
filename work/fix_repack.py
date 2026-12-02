from pathlib import Path
p=Path('work/pack_candidate.py');s=p.read_text(encoding='utf-8-sig');s=s.replace("parts[r['name']]", "parts[r['entry_offset']]").replace("raws[r['name']]", "raws[r['entry_offset']]").replace("replacements.get(r['name'],", "replacements.get(r['entry_offset'],")
s=s.replace("parts[name]", "parts[next(r['entry_offset'] for r in rows if r['name']==name)]").replace("v=pack({name:mem.getvalue()})", "v=pack({next(r['entry_offset'] for r in rows if r['name']==name):mem.getvalue()})")
a=s.index('noop=pack({})');e=s.index("font=Path(",a);s=s[:a]+"assert pack({})==b,'no-op repack must be byte exact'\n"+s[e:];p.write_text(s,encoding='utf8')
