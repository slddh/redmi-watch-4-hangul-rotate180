from pathlib import Path
from fontTools.ttLib import TTFont
for p in [Path('work/extracted_fonts/MiSansW_Regular.ttf'),Path('work/korean_source/NanumGothic-Regular.ttf')]:
 f=TTFont(p);print(p.name,len(f.getGlyphOrder()),f['OS/2'].usWinAscent,f['OS/2'].usWinDescent,f['head'].yMin,f['head'].yMax)
