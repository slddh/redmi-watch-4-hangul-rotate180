from pathlib import Path
import json

source=Path('work/emulate_ap_lvgl_freetype.py').read_text(encoding='utf8').split('\nresults=[run(p)')[0]
old='for cp in [0x41,0x4e2d,0x6587,0xac00,0xd55c,0xae00,0xd7a3,0x3131]:'
new='for cp in [0x2744,0xfe0f,0xfe0e,0x2764,0x1f9e1,0x1f600,0x1f44d,0x200d,0xd55c]:'
assert source.count(old)==1
source=source.replace(old,new)
namespace={'__name__':'emoji_test_engine'}
exec(compile(source,'derived_ap_lvgl_emoji_probe','exec'),namespace)
results=[namespace['run'](path) for path in [Path('work/extracted_fonts/MiSansW_Regular.ttf'),Path('outputs/韩文离线候选/MiSansW_Regular.hangul.compact.experimental.ttf')]]
report={'date':'2026-10-21','scope':'Execute original AP LVGL/FreeType standalone font callback for selected emoji-related codepoints and a Hangul control. Uses existing bounded virtual file/allocator harness.','limitations':['No full font-family fallback, Emoji_Local manager, notification decoder, sequence shaping or physical device execution','Missing selector mapping alone is not a font defect: sequence processing should handle selectors without drawing independent boxes'],'results':results}
Path('outputs/韩文离线候选/emoji固件字体回调对照.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
for result in results:
    print(json.dumps({'file':result['file'],'24px':[{k:x[k] for k in ['codepoint','callback_return','glyph_missing']} for x in result['glyph_callback_results'] if x['pixel_size']==24]},ensure_ascii=True))
