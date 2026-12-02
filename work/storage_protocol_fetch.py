import urllib.request
from pathlib import Path
h={'User-Agent':'Privacy-preserving-readonly-query-research'}
paths=['lib/src/features/devices/controllers/device_manager.dart','lib/src/device/xiaomi/system/xiaomi_system.dart','lib/src/daemon/daemon_endpoint.dart','lib/src/daemon/daemon_client.dart','protos/xiaomi/wear.proto','protos/xiaomi/wear_system.proto']
for p in paths:
 try:
  d=urllib.request.urlopen(urllib.request.Request('https://raw.githubusercontent.com/zxor-org/OronBox/v1.1.3/'+p,headers=h),timeout=30).read();(Path('work/query_source')/p.replace('/','__')).write_bytes(d);print('SAVED',p)
 except Exception as e:print('UNAVAILABLE',p,type(e).__name__)
