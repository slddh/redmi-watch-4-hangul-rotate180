from pathlib import Path
import json,hashlib,time
from fontTools.ttLib import TTFont
f=TTFont('work/extracted_fonts/MiSansW_Regular.ttf');expect={cp:f.getGlyphID(gn) for cp,gn in f.getBestCmap().items()};f.close()
src=Path('work/emulate_ap_freetype_no_timer.py').read_text(encoding='utf8').split("if __name__=='__main__':")[0]
src=src.replace('codes=[0x41,0x4e2d,0x6587,0xac00,0xd55c,0xae00,0xd7a3,0x3131]','codes=sorted(EXPECTED)').replace('for size in [18,24,32,40]:','for size in []:').replace(" print(json.dumps({k:v for k,v in r.items() if k!='glyph_raster_results'}));return r"," return r")
ns={'EXPECTED':expect};exec(compile(src,'firmware_full_original_cmap_probe','exec'),ns);results=[]
for p in [Path('work/extracted_fonts/MiSansW_Regular.ttf'),Path('outputs/韩文离线候选/MiSansW_Regular.hangul.compact.experimental.ttf')]:
 r=ns['run'](p);bad=[{'codepoint':f'U+{cp:04X}','expected':gi,'actual':r['selected_glyph_indices'][f'U+{cp:04X}']} for cp,gi in expect.items() if r['selected_glyph_indices'][f'U+{cp:04X}']!=gi];assert not bad
 results.append({'font':p.name,'sha256':r['sha256'],'original_characters_checked':len(expect),'mismatches':bad,'actual_firmware_freetype_functions_executed':True})
report={'scope':'Actual firmware FreeType initialization, font open and FT_Get_Char_Index for all original Unicode cmap entries. No desktop renderer substitutes. File IO/allocator/environment hooked.','results':results,'limitations':['Mapping only, not an exhaustive firmware-rendered comparison for all original characters','Does not execute a complete notification or hardware renderer']}
Path('outputs/韩文离线候选/原字符映射固件引擎全量复核.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(report,ensure_ascii=False))
