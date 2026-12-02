from pathlib import Path
import json,hashlib
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives import hashes
from cryptography.exceptions import InvalidSignature
pub=load_pem_public_key(Path('work/ota_public_key.pem').read_bytes());out=Path('outputs/韩文离线候选');files={'original':Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin'),'candidate_v1':out/'n65_1.6.161_hangul_CANDIDATE.bin.UNVERIFIED_DO_NOT_FLASH','candidate_v2':out/'n65_1.6.161_hangul_v2.bin.SIGNATURE_INVALID_DO_NOT_FLASH'};results={}
for nm,p in files.items():
 b=p.read_bytes();sig=b[-260:-4];payload=b[:-260]
 try:pub.verify(sig,payload,padding.PKCS1v15(),hashes.SHA256());valid=True
 except InvalidSignature:valid=False
 results[nm]={'size':len(b),'sha256':hashlib.sha256(b).hexdigest(),'signed_payload_sha256':hashlib.sha256(payload).hexdigest(),'signature_valid':valid,'signature_length':len(sig),'signed_range_start':0,'signed_range_end_exclusive':len(payload)}
assert results['original']['signature_valid'] and not results['candidate_v1']['signature_valid'] and not results['candidate_v2']['signature_valid']
b=bytearray(files['original'].read_bytes());b[0]^=1
try:pub.verify(bytes(b[-260:-4]),bytes(b[:-260]),padding.PKCS1v15(),hashes.SHA256());raise RuntimeError('mutation unexpectedly accepted')
except InvalidSignature:pass
r={'algorithm':'RSASSA-PKCS1-v1_5','hash':'SHA-256','key_bits':2048,'exponent':65537,'key_fingerprint_sha256':hashlib.sha256(Path('work/ota_public_key.pem').read_bytes()).hexdigest(),'public_key_origin':'ASCII hex modulus in original OTA bootstrap, raw OTA component offset 124176; no device keys accessed','single_bit_mutation_negative_control_pass':True,'results':results,'conclusion':'Original signature validates. Both Korean candidates fail signature verification. No private signing key available; CRC changes cannot create manufacturer signature.'}
(out/'RSA签名对照验证.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(r,ensure_ascii=True,indent=2))
