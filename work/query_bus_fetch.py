import urllib.request
from pathlib import Path
h={'User-Agent':'Readonly-query-research'}
for p in ['lib/src/command_bus/local_command_bus.dart','lib/src/host/application_host.dart']:
 d=urllib.request.urlopen(urllib.request.Request('https://raw.githubusercontent.com/zxor-org/OronBox/v1.1.3/'+p,headers=h),timeout=30).read();(Path('work/query_source')/p.replace('/','__')).write_bytes(d)
print('COMMAND_BUS_PUBLIC_SOURCE_SAVED')
