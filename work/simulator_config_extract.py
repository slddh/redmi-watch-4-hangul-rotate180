import urllib.request,json,struct,zlib,hashlib
from pathlib import Path
entries=json.loads(Path('work/watch_simulator_zip_index.json').read_text())
url=json.loads(Path('work/watch_simulator_public_releases.json').read_text())[0]['assets'][0]['url'];dest=Path('work/watch_simulator_config');dest.mkdir(exist_ok=True)
names=['MiWatchEmulator/run_emu_RedmiWatch4.cmd','MiWatchEmulator/avd/RedmiWatch4.vvd/config.ini','MiWatchEmulator/avd/RedmiWatch4.vvd/hardware-qemu.ini','MiWatchEmulator/versions.json']
result=[]
for name in names:
 e=next(x for x in entries if x['name']==name);start=e['local_offset'];end=start+30+len(name.encode())+1024+e['compressed']-1
 r=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Simulator-config-audit','Range':f'bytes={start}-{end}'}),timeout=30);assert r.status==206;b=r.read(end-start+1);r.close();h=struct.unpack_from('<4s5H3I2H',b);assert h[0]==b'PK\x03\x04';p=30+h[9]+h[10];packed=b[p:p+e['compressed']];raw=zlib.decompress(packed,-15) if e['method']==8 else packed;assert len(raw)==e['size'] and zlib.crc32(raw)==h[6];(dest/Path(name).name).write_bytes(raw)
 result.append({'file':name,'size':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
print(json.dumps(result))
for p in dest.iterdir():
 print('FILE',p.name)
 for line in p.read_text(encoding='utf8',errors='replace').splitlines():
  if p.name=='run_emu_RedmiWatch4.cmd' or any(k in line for k in ['hw.cpu.arch','hw.ramSize','disk.systemPartition','disk.dataPartition','kernel.path','image.sysdir','hw.lcd','hw.gpu','hypervisor']):print(line)
