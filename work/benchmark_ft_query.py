from pathlib import Path
import time
src=Path('work/emulate_ap_freetype_no_timer.py').read_text(encoding='utf8').split("if __name__=='__main__':")[0]
src=src.replace('codes=[0x41,0x4e2d,0x6587,0xac00,0xd55c,0xae00,0xd7a3,0x3131]','codes=range(0xac00,0xac00+1000)').replace('for size in [18,24,32,40]:','for size in []:').replace(" print(json.dumps({k:v for k,v in r.items() if k!='glyph_raster_results'}));return r"," return r")
ns={};exec(compile(src,'font_query_benchmark','exec'),ns);start=time.perf_counter();r=ns['run'](Path('outputs/韩文离线候选/MiSansW_Regular.hangul.compact.experimental.ttf'));print({'queries':len(r['selected_glyph_indices']),'seconds':time.perf_counter()-start})
