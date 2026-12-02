import urllib.request,json,hashlib
from pathlib import Path
h={'User-Agent':'Readonly-font-source-audit'};d=Path('work/korean_source');d.mkdir(exist_ok=True)
def fetch(u):return urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=60).read()
commit=json.loads(fetch('https://api.github.com/repos/google/fonts/commits/main'))['sha'];items=json.loads(fetch(f'https://api.github.com/repos/google/fonts/contents/ofl/nanumgothic?ref={commit}'));records=[]
for it in items:
 if it['name'] in ['NanumGothic-Regular.ttf','NanumGothic-Bold.ttf','OFL.txt','METADATA.pb','DESCRIPTION.en_us.html']:
  data=fetch(it['download_url']);(d/it['name']).write_bytes(data);records.append({'name':it['name'],'url':it['download_url'],'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
Path('outputs/korean_font_source.json').write_text(json.dumps({'repo':'google/fonts','commit':commit,'files':records},indent=2),encoding='utf8');print(json.dumps(records))
