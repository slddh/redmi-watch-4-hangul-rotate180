from pathlib import Path
from fontTools.ttLib import TTFont
import hashlib,json,struct

root=Path('outputs/韩文离线候选')
fonts=[Path('work/extracted_fonts/MiSansW_Regular.ttf'),root/'MiSansW_Regular.hangul.compact.experimental.ttf',Path('work/extracted_fonts/MiSansW_Medium.ttf')]
points=[0x2744,0xFE0F,0xFE0E,0x2764,0x1F9E1,0x1F600,0x1F44D,0x200D]
results=[]
maps=[]
for path in fonts:
    font=TTFont(path);cmap=font.getBestCmap();maps.append(cmap)
    results.append({'file':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
        'cmap_formats':sorted(set(t.format for t in font['cmap'].tables)),
        'coverage':{f'U+{cp:04X}':{'mapped':cp in cmap,'glyph':cmap.get(cp)} for cp in points}})
base=maps[0];new=maps[1]
removed=[cp for cp in base if cp not in new]
changed=[cp for cp in base if new.get(cp)!=base[cp]]
ap=Path('work/vela_ap.bin').read_bytes()
start=ap.index(b'{\n    "emoji-list"');end=ap.index(b'\0',start)
config=json.loads(ap[start:end])
package=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()
emoji_entries=[]
for pos in range(447720,498536,128):
    typ,opt,offset,size=struct.unpack_from('<HHII',package,pos)
    name=package[pos+12:pos+128].split(b'\0',1)[0].decode('utf8')
    if 'emoji' in name.lower():emoji_entries.append(name)
report={
    'date':'2026-10-21',
    'scope':'Static comparison of saved original/candidate fonts and stock firmware configuration. No device access.',
    'user_report':{'firmware_install_succeeded':True,'hangul_notifications_display':True,'emoji_boxes_also_present_on_original_firmware':True,'candidate_identity':'User-reported installation; no device firmware hash read'},
    'image_observations':{'phone':'Snowflake at end of notification title; orange heart in the separate body text','watch':'Korean notification title readable; two outlined missing-glyph boxes at snowflake position','limitation':'Raster images do not reveal exact notification code points'},
    'fonts':results,
    'original_mappings_removed':len(removed),'original_mappings_changed':len(changed),
    'embedded_font_config':config,'container_entries_with_emoji_in_name':emoji_entries,
    'unicode_reference':{'url':'https://www.unicode.org/Public/emoji/15.1/emoji-test.txt','snowflake_emoji_sequence':['U+2744','U+FE0F'],'snowflake_text_codepoint':'U+2744'},
    'interpretation':'Pre-existing emoji limitation confirmed by user. Missing base glyph plus separately handled variation selector is a candidate explanation for two boxes; actual received text and full notification fallback path have not been captured or emulated.',
    'not_established':['No conclusion that all emoji fail','No conclusion that two boxes necessarily mean a UTF-16 surrogate-pair bug','Embedded Emoji_Local range does not establish any upstream remapping behavior','No claim of device repair or verified recovery'],
    'device_commands_sent':False
}
(root/'emoji问题静态核查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'fonts':results,'original_mappings_removed':len(removed),'original_mappings_changed':len(changed),'emoji_config':config['emoji-list'],'container_emoji_entries':emoji_entries},ensure_ascii=True))
