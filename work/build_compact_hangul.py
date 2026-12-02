from pathlib import Path
import copy,json,hashlib
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.ttProgram import Program
out=Path('outputs/韩文离线候选');src=Path('work/extracted_fonts/MiSansW_Regular.ttf');don=Path('work/korean_source/NanumGothic-Regular.ttf');f=TTFont(src,recalcBBoxes=False,recalcTimestamp=False);d=TTFont(don,recalcBBoxes=False,recalcTimestamp=False)
assert f['head'].unitsPerEm==d['head'].unitsPerEm==1000
old_order=f.getGlyphOrder()[:];old_cmap=f.getBestCmap().copy();old_metrics=f['hmtx'].metrics.copy();old_vm=f['vmtx'].metrics.copy();old_bytes={g:f['glyf'][g].compile(f['glyf']) for g in old_order};dc=d.getBestCmap();cps=sorted((set(range(0xac00,0xd7a4))|set(range(0x3130,0x3190)))&set(dc)-set(old_cmap));needed=set()
def add(g):
 if g in needed:return
 needed.add(g)
 if d['glyf'][g].isComposite():
  for comp in d['glyf'][g].components:add(comp.glyphName)
for cp in cps:add(dc[cp])
names=[g for g in d.getGlyphOrder() if g in needed];rename={g:'kr_native_'+g for g in names}
for gname in names:
 g=copy.deepcopy(d['glyf'][gname])
 if g.isComposite():
  for comp in g.components:comp.glyphName=rename[comp.glyphName]
 if hasattr(g,'program'):
  g.program=Program();g.program.fromBytecode([])
 f['glyf'].glyphs[rename[gname]]=g;f['hmtx'].metrics[rename[gname]]=d['hmtx'][gname]
 if not hasattr(g,'yMax'):g.recalcBounds(d['glyf'])
 f['vmtx'].metrics[rename[gname]]=(old_vm[old_cmap[0x4e2d]][0],1000-getattr(g,'yMax',0))
f.setGlyphOrder(old_order+[rename[g] for g in names]);mapping={cp:rename[dc[cp]] for cp in cps}
for sub in f['cmap'].tables:
 if sub.isUnicode() and sub.format in (4,12):sub.cmap.update(mapping)
f['OS/2'].ulUnicodeRange2|=(1<<(56-32))|(1<<(51-32))
# Recompute actual point/component maxima for added composites, retaining original global hint programs.
f['maxp'].recalc(f)
dest=out/'MiSansW_Regular.hangul.compact.experimental.ttf';f.save(dest);v=TTFont(dest,checkChecksums=2,recalcBBoxes=False,recalcTimestamp=False);vc=v.getBestCmap()
checks={'original_glyph_order_prefix_unchanged':v.getGlyphOrder()[:len(old_order)]==old_order,'original_cmap_preserved':all(vc.get(c)==g for c,g in old_cmap.items()),'original_hmetrics_preserved':all(v['hmtx'][g]==m for g,m in old_metrics.items()),'original_vmetrics_preserved':all(v['vmtx'][g]==m for g,m in old_vm.items()),'original_glyph_bytes_preserved':all(v['glyf'][g].compile(v['glyf'])==old_bytes[g] for g in old_order),'all_modern_hangul_present':all(c in vc for c in range(0xac00,0xd7a4))}
assert all(checks.values()),checks
for tag in v.keys():
 if tag!='GlyphOrder':v[tag]
b=dest.read_bytes();pad=b+bytes((-len(b))%4);assert sum(int.from_bytes(pad[i:i+4],'big') for i in range(0,len(pad),4))&0xffffffff==0xb1b0afba
r={'status':'COMPACT_LOCAL_FONT_EXPERIMENT','output_size':len(b),'output_sha256':hashlib.sha256(b).hexdigest(),'original_size':src.stat().st_size,'font_size_increase':len(b)-src.stat().st_size,'previous_expanded_font_size':(out/'MiSansW_Regular.hangul.experimental.ttf').stat().st_size,'added_modern_syllables':11172,'added_compatibility_jamo':sum(0x3130<=c<=0x318f for c in cps),'additional_support_glyphs':len(names)-len(cps),'new_total_glyphs':len(v.getGlyphOrder()),'composites_preserved_instead_of_flattened':True,'donor_hinting_removed':True,'checks':checks,'sfnt_checksum_pass':True,'limitations':['Desktop results only; embedded renderer and device memory remain unverified','No conjoining Jamo/GSUB/GPOS additions']};(out/'字体紧凑增补验证.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(r))
