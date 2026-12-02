from pathlib import Path
import json,hashlib,copy
from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import DecomposingRecordingPen,RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.misc.roundTools import otRound
out=Path('outputs/韩文离线候选');out.mkdir(exist_ok=True)
src=Path('work/extracted_fonts/MiSansW_Regular.ttf');don=Path('work/korean_source/NanumGothic-Regular.ttf')
f=TTFont(src,recalcBBoxes=False,recalcTimestamp=False);d=TTFont(don,recalcBBoxes=False,recalcTimestamp=False)
old_vmetrics=f['vmtx'].metrics.copy() if 'vmtx' in f else {};old_order=f.getGlyphOrder()[:];old_cmap=f.getBestCmap().copy();old_metrics=f['hmtx'].metrics.copy();old_glyphbytes={g:f['glyf'][g].compile(f['glyf']) for g in old_order}
dc=d.getBestCmap();target=set(range(0xac00,0xd7a4))|set(range(0x3130,0x3190));newcodes=sorted((target&set(dc))-set(old_cmap));glyphset=d.getGlyphSet();scale=f['head'].unitsPerEm/d['head'].unitsPerEm;mapping={};neworder=old_order[:]
for cp in newcodes:
 name='kr_add_%04X'%cp;record=DecomposingRecordingPen(glyphset);glyphset[dc[cp]].draw(record);pen=TTGlyphPen(None);record.replay(TransformPen(pen,(scale,0,0,scale,0,0)));g=pen.glyph();g.recalcBounds(f['glyf']);f['glyf'].glyphs[name]=g
 width,lsb=d['hmtx'][dc[cp]];f['hmtx'].metrics[name]=(otRound(width*scale),otRound(lsb*scale));
 if old_vmetrics:
  default_advance=old_vmetrics[old_cmap[0x4e2d]][0];f['vmtx'].metrics[name]=(default_advance,1000-g.yMax)
 neworder.append(name);mapping[cp]=name
f.setGlyphOrder(neworder)
for sub in f['cmap'].tables:
 if sub.isUnicode() and sub.format in (4,12):sub.cmap.update(mapping)
f['OS/2'].ulUnicodeRange2 |= 1<<(56-32) # Hangul syllables bit
# Keep original name, layout, line metrics and old glyph IDs; new outline glyphs are unhinted.
dest=out/'MiSansW_Regular.hangul.experimental.ttf';f.save(dest)
v=TTFont(dest,checkChecksums=2,recalcBBoxes=False,recalcTimestamp=False);vc=v.getBestCmap()
checks={'original_glyph_order_prefix_unchanged':v.getGlyphOrder()[:len(old_order)]==old_order,'original_vmetrics_preserved':all(v['vmtx'][g]==m for g,m in old_vmetrics.items()),'original_cmap_preserved':all(vc.get(c)==g for c,g in old_cmap.items()),'original_hmetrics_preserved':all(v['hmtx'][g]==m for g,m in old_metrics.items()),'original_glyph_bytes_preserved':all(v['glyf'][g].compile(v['glyf'])==old_glyphbytes[g] for g in old_order),'all_modern_hangul_present':all(c in vc and vc[c]!='.notdef' for c in range(0xac00,0xd7a4)),'original_line_metrics_preserved':all(getattr(v[t],a)==getattr(TTFont(src)[t],a) for t,a in [('hhea','ascent'),('hhea','descent'),('hhea','lineGap'),('OS/2','usWinAscent'),('OS/2','usWinDescent')])}
assert all(checks.values()),checks
bounds=[(v['glyf'][g].yMin,v['glyf'][g].yMax) for g in mapping.values() if v['glyf'][g].numberOfContours]
r={'original_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'donor_sha256':hashlib.sha256(don.read_bytes()).hexdigest(),'output_sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'output_size':dest.stat().st_size,'original_codepoints':len(old_cmap),'added_codepoints':len(newcodes),'added_modern_syllables':sum(0xac00<=c<=0xd7a3 for c in mapping),'added_compatibility_jamo':sum(0x3130<=c<=0x318f for c in mapping),'old_glyph_count':len(old_order),'new_glyph_count':len(neworder),'new_outline_y_min':min(a for a,z in bounds),'new_outline_y_max':max(z for a,z in bounds),'checks':checks,'limitations':['No added U+1100-11FF conjoining Jamo; donor does not cover it','Donor layout/GPOS/GSUB and hinting not imported; decomposed Korean shaping not validated','System notification renderer and device memory not tested','MiSans base and Nanum donor have separate licenses; local experiment only']}
(out/'字体增补验证.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');(out/'NanumGothic-OFL.txt').write_bytes(Path('work/korean_source/OFL.txt').read_bytes());print(json.dumps(r,ensure_ascii=True))
