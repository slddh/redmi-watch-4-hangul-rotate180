from fontTools.ttLib import TTFont
from pathlib import Path
from collections import Counter
f=TTFont('work/korean_source/NanumGothic-Regular.ttf');c=f.getBestCmap();names={c[x] for x in range(0xac00,0xd7a4)};g=f['glyf'];print('DONOR_SYLLABLE_TYPES',Counter('composite' if g[n].isComposite() else 'outline' for n in names));print('RAW_GLYF_TABLE_BYTES',len(f.getTableData('glyf')))
print('CANDIDATE_GLYF_BYTES',len(TTFont('outputs/韩文离线候选/MiSansW_Regular.hangul.experimental.ttf').getTableData('glyf')))
