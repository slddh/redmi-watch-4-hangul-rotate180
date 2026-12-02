from pathlib import Path
p=Path('work/build_hangul.py');s=p.read_text(encoding='utf-8-sig');s=s.replace("old_order=f.getGlyphOrder()[:];", "old_vmetrics=f['vmtx'].metrics.copy() if 'vmtx' in f else {};old_order=f.getGlyphOrder()[:];")
s=s.replace("neworder.append(name);mapping[cp]=name", "\n if old_vmetrics:\n  default_advance=old_vmetrics[old_cmap[0x4e2d]][0];f['vmtx'].metrics[name]=(default_advance,1000-g.yMax)\n neworder.append(name);mapping[cp]=name")
s=s.replace("'original_cmap_preserved':", "'original_vmetrics_preserved':all(v['vmtx'][g]==m for g,m in old_vmetrics.items()),'original_cmap_preserved':")
p.write_text(s,encoding='utf8')
p=Path('work/pack_candidate.py');s=p.read_text(encoding='utf-8-sig');s=s.replace("assert pack({})==b,'no-op repack must be byte exact'", "noop=pack({})\nif noop!=b:\n print('NOOP_LENGTHS',len(noop),len(b));print('NOOP_DIFFS',[(i,b[i:i+8].hex(),noop[i:i+8].hex()) for i in range(min(len(b),len(noop))) if b[i]!=noop[i]][:16]);raise RuntimeError('no-op mismatch')")
p.write_text(s,encoding='utf8')
