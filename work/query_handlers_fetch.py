import urllib.request,json
from pathlib import Path
h={'User-Agent':'Readonly-capability-research'}
def get(u):return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=30))
t=get('https://api.github.com/repos/zxor-org/OronBox/git/trees/v1.1.3?recursive=1');paths=[x['path'] for x in t['tree'] if x['type']=='blob' and x['path'].endswith('.dart') and ('/commands/' in x['path'] or '/daemon/' in x['path'])];print(json.dumps(paths));d=Path('work/query_source')
for p in paths:
 if any(x in p for x in ['handler','daemon_server','device_commands','command_service']):
  data=urllib.request.urlopen(urllib.request.Request('https://raw.githubusercontent.com/zxor-org/OronBox/v1.1.3/'+p,headers=h),timeout=30).read();(d/p.replace('/','__')).write_bytes(data)
for repo in ['external_lvgl','external_uikit']:
 try:
  m=get('https://api.github.com/repos/open-vela/'+repo);tree=get(m['trees_url'].replace('{/sha}','/'+m['default_branch'])+'?recursive=1');ps=[x['path'] for x in tree['tree'] if any(z in x['path'] for z in ['font_manager','lvx_font','font_utils'])];print('FONT_REPO',repo,json.dumps(ps));Path('work/'+repo+'_font_paths.json').write_text(json.dumps({'repo':repo,'branch':m['default_branch'],'tree_sha':tree['sha'],'paths':ps},indent=2),encoding='utf8')
 except Exception as e:print('PUBLIC_REPO_UNAVAILABLE',repo,type(e).__name__)
