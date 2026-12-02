import urllib.request,json
from pathlib import Path
h={'User-Agent':'Firmware-readonly-audit'}
def get(u):return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=30))
for page in range(1,5):
 rels=get(f'https://api.github.com/repos/hrk666666/firmware-archives-public/releases?per_page=100&page={page}')
 for r in rels:
  for a in r['assets']:
   if a['name']=='lchz.watch.n65_v1.6.161_full_9fd4c846.bin':
    out={'release':r['html_url'],'tag':r['tag_name'],'body':r['body'],'asset':{k:a.get(k) for k in ['name','size','digest','browser_download_url','created_at']}}
    Path('outputs/source_provenance.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8'); print(json.dumps(out,ensure_ascii=True))
 if len(rels)<100:break
paths=json.loads(Path('work/oronbox_paths.json').read_text())
for path in paths[:2]:
 data=urllib.request.urlopen(urllib.request.Request('https://raw.githubusercontent.com/zxor-org/OronBox/main/'+path,headers=h),timeout=30).read();Path('work/'+Path(path).name).write_bytes(data)
print('SOURCE_SAVED')
