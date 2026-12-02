from pathlib import Path
import subprocess,json
p=subprocess.run([r'C:\Program Files\OronBox\oronbox.exe','--nogui','daemon','status','--json','--quiet','--no-autostart'],capture_output=True,timeout=12,creationflags=subprocess.CREATE_NO_WINDOW)
r={'command':'daemon status --no-autostart','exit_code':p.returncode,'daemon_autostart_allowed':False,'device_info_requested':False,'device_key_files_accessed_by_this_script':False,'raw_output_saved':False}
# Do not expose raw application logs or identifiers.
for line in p.stdout.decode('utf8',errors='replace').splitlines():
 try:o=json.loads(line)
 except ValueError:continue
 if isinstance(o,dict):
  r['success']=o.get('success',o.get('ok'))
  err=o.get('error')
  if isinstance(err,dict):r['error_code']=err.get('code')
r['error_categories']=[x for x in ['FileSystemException','SocketException','Connection refused','protocol','endpoint'] if x.lower() in p.stderr.decode('utf8',errors='replace').lower()]
if p.returncode:r['result']='NO_EXISTING_DAEMON_AVAILABLE_OR_CONNECTION_FAILED'
else:r['result']='EXISTING_DAEMON_REPLIED'
Path('work/oronbox_daemon_probe.json').write_text(json.dumps(r,indent=2),encoding='utf8');print(json.dumps(r))
