from pathlib import Path
import json,time
import freetype
from fontTools.ttLib import TTFont
out=Path('outputs/韩文离线候选');oldp=Path('work/extracted_fonts/MiSansW_Regular.ttf');newp=out/'MiSansW_Regular.hangul.compact.experimental.ttf';old=freetype.Face.from_bytes(oldp.read_bytes());new=freetype.Face.from_bytes(newp.read_bytes());tests=[];t=time.time()
for px in [18,24,32,40]:
 new.set_pixel_sizes(0,px);bad=[];bounds=[0,0,0]
 for cp in range(0xac00,0xd7a4):
  if not new.get_char_index(cp):bad.append({'codepoint':cp,'reason':'missing_glyph'});continue
  try:
   new.load_char(cp,freetype.FT_LOAD_RENDER);s=new.glyph
   if s.bitmap.width==0 or s.bitmap.rows==0:bad.append({'codepoint':cp,'reason':'empty_bitmap'})
   bounds=[max(bounds[0],s.bitmap.width),max(bounds[1],s.bitmap.rows),max(bounds[2],s.bitmap_top)]
  except Exception as e:bad.append({'codepoint':cp,'reason':str(e)})
 tests.append({'pixel_size':px,'syllables_tested':11172,'failed':len(bad),'errors':bad,'maximum_bitmap_width_rows_top':bounds})
 assert not bad
print('ALL_HANGUL_RENDERED')
old.set_pixel_sizes(0,24);new.set_pixel_sizes(0,24);cmap=TTFont(oldp).getBestCmap();different=[]
def state(face,cp):
 face.load_char(cp,freetype.FT_LOAD_RENDER);s=face.glyph;return (s.advance.x,s.advance.y,s.bitmap_left,s.bitmap_top,s.bitmap.width,s.bitmap.rows,s.bitmap.pitch,bytes(s.bitmap.buffer))
for cp in sorted(cmap):
 if state(old,cp)!=state(new,cp):different.append(cp)
assert not different, different[:20]
r={'renderer':'Desktop FreeType '+'.'.join(map(str,freetype.version())),'hangul_results':tests,'original_characters_raster_compared_at_24px':len(cmap),'original_characters_raster_differences':different,'elapsed_seconds':round(time.time()-t,2),'limitations':['This is desktop FreeType, not the device renderer','No result for device partition space, cache memory or actual notification fallback','No conjoining Jamo/decomposed Korean shaping validation']}
(out/'紧凑韩文字形全量渲染验证.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(r,ensure_ascii=True))

