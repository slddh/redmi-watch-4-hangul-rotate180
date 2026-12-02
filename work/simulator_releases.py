import urllib.request,json
from pathlib import Path
headers={'User-Agent':'Read-only-font-simulator-research'}
repos=['m0tral/MiWatchEmulator']
for repo in repos:
 url=f'https://api.github.com/repos/{repo}/releases?per_page=8'
 data=json.load(urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=25))
 public=[{'tag':x['tag_name'],'url':x['html_url'],'assets':[{'name':a['name'],'size':a['size'],'digest':a.get('digest'),'url':a['browser_download_url']} for a in x['assets']]} for x in data]
 Path('work/watch_simulator_public_releases.json').write_text(json.dumps(public,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(public,ensure_ascii=False))
