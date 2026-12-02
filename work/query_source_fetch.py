import urllib.request,json
from pathlib import Path
h={'User-Agent':'Readonly-device-query-research'}
def get(u):return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=30))
rels=get('https://api.github.com/repos/zxor-org/OronBox/releases?per_page=10');print('RELEASES',[(r['tag_name'],r['name']) for r in rels[:6]])
ref=next((r['tag_name'] for r in rels if '1.1.3' in r['tag_name']),'main');tree=get(f'https://api.github.com/repos/zxor-org/OronBox/git/trees/{ref}?recursive=1');paths=[r['path'] for r in tree['tree'] if r['type']=='blob' and ((('cli' in r['path'].lower()) and r['path'].endswith(('.md','.dart'))) or r['path'].endswith(('info_system.dart','resource_system.dart')))];print('PATHS',json.dumps(paths));Path('work/oronbox_query_source_index.json').write_text(json.dumps({'ref':ref,'tree_sha':tree['sha'],'paths':paths},indent=2),encoding='utf8')
d=Path('work/query_source');d.mkdir(exist_ok=True)
for p in paths:
 if p.endswith('.md') or p.endswith(('info_system.dart','resource_system.dart')) or '/cli/' in p:
  data=urllib.request.urlopen(urllib.request.Request(f'https://raw.githubusercontent.com/zxor-org/OronBox/{ref}/{p}',headers=h),timeout=30).read();(d/p.replace('/','__')).write_bytes(data)
print('PUBLIC_SOURCE_SAVED')
