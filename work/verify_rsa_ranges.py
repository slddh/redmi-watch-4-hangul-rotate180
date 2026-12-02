from pathlib import Path
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
import hashlib,json,struct
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();pub=load_pem_public_key(Path('work/ota_public_key.pem').read_bytes());pn=pub.public_numbers();sig=b[-260:-4];decoded=pow(int.from_bytes(sig,'big'),pn.e,pn.n).to_bytes(256,'big');digest=decoded[-32:];hits=[]
for s in [0,4,68,72,76,92,96,447640,447644,447708,447712,447720,498540]:
 for e in [len(b)-268,len(b)-264,len(b)-260,len(b)-4,len(b),447636,447640]:
  if e<=s:continue
  h=hashlib.sha256(b[s:e]).digest()
  if h==digest:
   pub.verify(sig,b[s:e],padding.PKCS1v15(),hashes.SHA256());hits.append({'start':s,'end_exclusive':e,'length':e-s,'sha256':h.hex()})
r={'key_source':'original OTA bootstrap ASCII RSA public modulus at component offset 124176','key_bits':pub.key_size,'exponent':pn.e,'public_key_pem_sha256':hashlib.sha256(Path('work/ota_public_key.pem').read_bytes()).hexdigest(),'scheme':'RSASSA-PKCS1-v1_5 with SHA256','original_signature_verified_ranges':hits,'decoded_digest':digest.hex()}
print(json.dumps(r,indent=2));Path('outputs/韩文离线候选/原包签名验证.json').write_text(json.dumps(r,indent=2),encoding='utf8')
