from pathlib import Path
import json,hashlib
from PIL import Image,ImageDraw,ImageFont
out=Path('outputs/韩文离线候选');results=json.loads(Path('work/ap_freetype_full_hangul.json').read_text());a,b=results
fontpath=r'C:\Windows\Fonts\msyh.ttc';ui=ImageFont.truetype(fontpath,20);small=ImageFont.truetype(fontpath,16);title=ImageFont.truetype(fontpath,27)
im=Image.new('RGB',(1312,460),'white');d=ImageDraw.Draw(im);d.text((24,17),'固件自带字体引擎：增补前后字形对照',font=title,fill='#152536');d.text((26,57),'32 像素字形放大 2 倍；图片仅来自电脑隔离验证',font=small,fill='#596777')
chars=[0x41,0x4e2d,0x6587,0xac00,0xd55c,0xae00,0xd7a3,0x3131];left=192;cw=136
for j,cp in enumerate(chars):d.text((left+j*cw+20,100),f'U+{cp:04X}',font=small,fill='#667384')
for row,(r,kind,label,base) in enumerate([(a,'original','原版字体',230),(b,'candidate','增补字体',368)]):
 d.text((30,base-55),label,font=ui,fill='#152536');idx={(x['pixel_size'],x['codepoint']):x for x in r['glyph_raster_results']}
 for j,cp in enumerate(chars):
  x=left+j*cw;d.rounded_rectangle((x+6,base-88,x+cw-6,base+19),radius=8,fill='#f2f5f8');e=idx.get((32,f'U+{cp:04X}'))
  if e is None:d.text((x+cw//2-20,base-48),'缺字',font=ui,fill='#a35b56');continue
  pixels=(Path('work/ap_freetype_bitmaps')/kind/f'U{cp:04X}_32.gray').read_bytes();assert hashlib.sha256(pixels).hexdigest()==e['bitmap_sha256'];rows,width,pitch=e['rows'],e['width'],e['pitch'];mask=Image.frombytes('L',(abs(pitch),rows),pixels).crop((0,0,width,rows));mask=mask.resize((width*2,rows*2),Image.Resampling.NEAREST);im.paste((20,34,49),(x+(cw-width*2)//2,base-e['bitmap_top']*2),mask)
d.text((25,416),'此图不能证明手表启动、通知界面、NFC 或恢复流程已经通过验证。',font=small,fill='#596777');im.save(out/'固件字体引擎字形对照.png');print('PREVIEW_SAVED')
