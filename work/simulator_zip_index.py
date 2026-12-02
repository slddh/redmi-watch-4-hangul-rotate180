import urllib.request,struct,json
from pathlib import Path
url=json.loads(Path('work/watch_simulator_public_releases.json').read_text())[0]['assets'][0]['url']
r=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Font-simulator-index-audit','Range':'bytes=733008235-733139306'}),timeout=30)
info={'http_status':r.status,'content_range':r.headers.get('Content-Range'),'content_length':r.headers.get('Content-Length')}
b=r.read(1048576);r.close()
info['downloaded_bytes']=len(b)
if info['http_status']!=206:
 info['result']='RANGE_NOT_SUPPORTED_NO_FULL_DOWNLOAD'
else:
 i=b.rfind(b'PK\x05\x06');assert i>=0
 _,disk,startdisk,n1,n2,size,offset,comment=struct.unpack_from('<4s4H2IH',b,i)
 info.update({'entries':n2,'directory_size':size,'directory_offset':offset})
 total=733139307
 if offset>=total-len(b):directory=b[offset-(total-len(b)):offset-(total-len(b))+size]
 else:
  rr=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Font-simulator-index-audit','Range':f'bytes={offset}-{offset+size-1}'}),timeout=30);assert rr.status==206;directory=rr.read(size+1);rr.close()
 entries=[];p=0
 while p<len(directory):
  assert directory[p:p+4]==b'PK\x01\x02'
  v=struct.unpack_from('<4s6H3I5H2I',directory,p);namelen,extralen,commentlen=v[10:13];name=directory[p+46:p+46+namelen].decode('utf8',errors='replace');entries.append({'name':name,'compressed':v[8],'size':v[9],'local_offset':v[16],'method':v[4],'flags':v[3]});p+=46+namelen+extralen+commentlen
 info['result']='CENTRAL_DIRECTORY_ONLY';Path('work/watch_simulator_zip_index.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf8')
 print(json.dumps({'largest_entries':sorted(entries,key=lambda x:x['size'],reverse=True)[:20]},ensure_ascii=False))
Path('work/watch_simulator_range_audit.json').write_text(json.dumps(info,indent=2),encoding='utf8');print(json.dumps(info))

