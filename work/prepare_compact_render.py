from pathlib import Path
p=Path('work/exhaustive_render.py');s=p.read_text(encoding='utf-8-sig').replace('MiSansW_Regular.hangul.experimental.ttf','MiSansW_Regular.hangul.compact.experimental.ttf').replace('韩文字形全量渲染验证.json','紧凑韩文字形全量渲染验证.json');Path('work/exhaustive_render_compact.py').write_text(s,encoding='utf8')
