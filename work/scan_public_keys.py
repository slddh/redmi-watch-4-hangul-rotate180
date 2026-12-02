from pathlib import Path
import re,json,hashlib
from cryptography.hazmat.primitives.serialization import load_der_public_key,load_pem_public_key
from cryptography.hazmat.primitives.asymmetric import rsa
b0=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();files={'ota_boot':b0[92:447636],'ap':Path('work/vela_ap.bin').read_bytes(),'bl':Path('work/vela_bl.bin').read_bytes()};results=[]
for nm,b in files.items():
 for m in re.finditer(rb'\x30\x82',b):
  p=m.start();n=int.from_bytes(b[p+2:p+4],'big')+4
  if n<128 or n>1024:continue
  try:k=load_der_public_key(b[p:p+n])
  except Exception:continue
  if isinstance(k,rsa.RSAPublicKey):
   pub=k.public_numbers();results.append({'component':nm,'offset':p,'der_length':n,'bits':k.key_size,'e':pub.e,'n_hex':hex(pub.n),'fingerprint':hashlib.sha256(b[p:p+n]).hexdigest()})
print('RSA_PUBLIC_KEYS',len(results));print(json.dumps([{k:v for k,v in r.items() if k!='n_hex'} for r in results],indent=2));Path('work/public_key_candidates.json').write_text(json.dumps(results,indent=2),encoding='utf8')
