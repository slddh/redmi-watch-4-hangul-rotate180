from pathlib import Path
import struct,json
results=[]
for p in Path('work/extracted_fonts').glob('*.ttf'):
 b=p.read_bytes();nt=struct.unpack_from('>H',b,4)[0];tabs={}
 for i in range(nt):
  tag,chk,o,n=struct.unpack_from('>4sIII',b,12+i*16);tabs[tag.decode()]=(o,n)
 o,n=tabs['cmap'];num=struct.unpack_from('>H',b,o+2)[0];codes=set();formats=[]
 for i in range(num):
  plat,enc,sub=struct.unpack_from('>HHI',b,o+4+i*8);s=o+sub;fmt=struct.unpack_from('>H',b,s)[0];formats.append([plat,enc,fmt])
  if plat not in (0,3):continue
  if fmt==4:
   sc=struct.unpack_from('>H',b,s+6)[0]//2;ends=struct.unpack_from('>'+str(sc)+'H',b,s+14);st=s+16+sc*2;starts=struct.unpack_from('>'+str(sc)+'H',b,st);deltas=struct.unpack_from('>'+str(sc)+'h',b,st+sc*2);ro=st+sc*4;ranges=struct.unpack_from('>'+str(sc)+'H',b,ro)
   for j,(a,z) in enumerate(zip(starts,ends)):
    for c in range(a,min(z,65534)+1):
     if ranges[j]:
      idx=ro+j*2+ranges[j]+2*(c-a);g=struct.unpack_from('>H',b,idx)[0];g=(g+deltas[j])&65535 if g else 0
     else:g=(c+deltas[j])&65535
     if g:codes.add(c)
  elif fmt==12:
   ng=struct.unpack_from('>I',b,s+12)[0]
   for j in range(ng):
    a,z,g=struct.unpack_from('>III',b,s+16+j*12);codes.update(range(a+(g==0),z+1))
 ranges={'Hangul_syllables':(0xac00,0xd7a3),'Hangul_Jamo':(0x1100,0x11ff),'Hangul_compatibility':(0x3130,0x318f),'CJK_basic':(0x4e00,0x9fff)}
 r={'font':p.name,'tables':list(tabs),'cmap_formats':formats,'mapped_codepoints':len(codes),'coverage':{k:{'present':sum(a<=x<=z for x in codes),'range_size':z-a+1} for k,(a,z) in ranges.items()},'test':{c:ord(c) in codes for c in '한국어알림안녕하세요中文通知'}};results.append(r)
 print(json.dumps(r,ensure_ascii=True))
Path('outputs/font_coverage.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')

