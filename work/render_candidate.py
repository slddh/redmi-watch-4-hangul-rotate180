from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from fontTools.ttLib import TTFont
out=Path('outputs/韩文离线候选');p=out/'MiSansW_Regular.hangul.experimental.ttf';im=Image.new('RGB',(1160,610),'white');d=ImageDraw.Draw(im);label=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',20)
d.text((24,18),'Offline font rendering: original vs Korean candidate (desktop FreeType)',font=label,fill='#222222')
text='中文通知  한국어 알림  안녕하세요  你好 ABC 123'
for y,path,title in [(75,'work/extracted_fonts/MiSansW_Regular.ttf','Original'),(190,str(p),'Candidate')]:
 d.text((24,y),title,font=label,fill='#444444');f=ImageFont.truetype(path,32);d.text((24,y+35),text,font=f,fill='#111111')
for y,size in [(320,18),(385,24),(460,40)]:
 d.text((24,y),f'Candidate {size}px',font=label,fill='#444444');f=ImageFont.truetype(str(p),size);d.text((235,y),'中文 한글 알림 가나다라마  ㄱㄴㄷ  ABC 123',font=f,fill='#111111')
d.text((24,568),'Device notification rendering, memory use and flashing compatibility are NOT tested.',font=label,fill='#9c2222');im.save(out/'韩文字体桌面预览.png')
# Trigger parsing of every saved table and check sfnt checksum sum = B1B0AFBA.
f=TTFont(p,checkChecksums=2)
for t in f.keys():
 if t!='GlyphOrder':f[t]
b=p.read_bytes();b+=bytes((-len(b))%4);s=sum(int.from_bytes(b[i:i+4],'big') for i in range(0,len(b),4))&0xffffffff
assert s==0xb1b0afba,hex(s)
print('ALL_FONT_TABLES_READ; SFNT_CHECKSUM_PASS; PREVIEW_SAVED')
