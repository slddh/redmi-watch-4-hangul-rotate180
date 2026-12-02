import urllib.request,json,hashlib
from pathlib import Path
h={'User-Agent':'Readonly-firmware-analysis'};found=[]
for page in range(1,5):
 req=urllib.request.Request(f'https://api.github.com/repos/hrk666666/firmware-archives-public/releases?per_page=100&page={page}',headers=h);rs=json.load(urllib.request.urlopen(req,timeout=30))
 for r in rs:
  if 'lchz.watch.n65-' not in r['tag_name']:continue
  found.append({'tag':r['tag_name'],'body':r['body'],'release_url':r['html_url'],'assets':[{k:a.get(k) for k in ['name','size','digest','browser_download_url']} for a in r['assets']]})
 if len(rs)<100:break
Path('work/n65_release_controls.json').write_text(json.dumps(found,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps([{'tag':r['tag'],'assets':[{'name':a['name'],'size':a['size']} for a in r['assets']]} for r in found]))
