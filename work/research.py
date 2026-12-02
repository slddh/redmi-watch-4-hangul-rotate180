import urllib.request,json
from pathlib import Path
h={'User-Agent':'Firmware-readonly-audit'}
def get(u):
 return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=30))
repo=get('https://api.github.com/repositories/1340822909');print('SOURCE_REPO',repo['full_name'])
rels=get(repo['url']+'/releases?per_page=100')
for r in rels:
 for a in r['assets']:
  if a['name']=='lchz.watch.n65_v1.6.161_full_9fd4c846.bin':
   out={'repo':repo['full_name'],'release':r['html_url'],'tag':r['tag_name'],'body':r['body'],'asset':{k:a.get(k) for k in ['name','size','digest','browser_download_url','created_at']}}
   Path('outputs/source_provenance.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8'); print(json.dumps(out,ensure_ascii=False))
t=get('https://api.github.com/repos/zxor-org/OronBox/git/trees/main?recursive=1')
paths=[x['path'] for x in t['tree'] if x['type']=='blob' and any(v in x['path'].lower() for v in ['firmware','ota','font'])]
Path('work/oronbox_paths.json').write_text(json.dumps(paths),encoding='utf8');print('SOURCE_PATHS',json.dumps(paths))
