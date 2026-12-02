import urllib.request,json
from pathlib import Path
base='https://api.github.com/repos/zxor-org/OronBox/git/trees/v1.1.3?recursive=1'
t=json.load(urllib.request.urlopen(urllib.request.Request(base,headers={'User-Agent':'Storage-query-audit'}),timeout=25))
paths=[x['path'] for x in t['tree'] if x['type']=='blob' and any(k in x['path'] for k in ('plugin_host','plugin_manager','plugin_bridge','host_api','command_protocol'))]
print('\n'.join(paths))
Path('work/plugin_source_paths.json').write_text(json.dumps(paths))
for p in paths:
 if p.endswith('.dart'):
  d=urllib.request.urlopen('https://raw.githubusercontent.com/zxor-org/OronBox/v1.1.3/'+p,timeout=25).read();(Path('work/query_source')/p.replace('/','__')).write_bytes(d)
