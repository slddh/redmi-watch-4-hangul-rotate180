import urllib.request,json
from pathlib import Path
h={'User-Agent':'Firmware-readonly-audit'}
t=json.load(urllib.request.urlopen(urllib.request.Request('https://api.github.com/repos/zxor-org/OronBox/git/trees/main?recursive=1',headers=h),timeout=30));paths=[x['path'] for x in t['tree'] if x['type']=='blob' and x['path'].endswith('.dart') and any(s in x['path'] for s in ['resource_install_service','xiaomi','file_transfer'])]
Path('work/source_paths.json').write_text(json.dumps(paths),encoding='utf8');print('\n'.join(paths))
for path in paths:
 if any(s in path for s in ['resource_install_service','transfer','install']):
  data=urllib.request.urlopen(urllib.request.Request('https://raw.githubusercontent.com/zxor-org/OronBox/main/'+path,headers=h),timeout=30).read();Path('work/'+Path(path).name).write_bytes(data)
