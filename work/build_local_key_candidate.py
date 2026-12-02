from pathlib import Path
import hashlib,json,struct,zlib
from cryptography.hazmat.primitives.asymmetric import rsa,padding
from cryptography.hazmat.primitives import hashes,serialization
out=Path('outputs/韩文离线候选');original=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();b=bytearray((out/'n65_1.6.161_hangul_v2.bin.SIGNATURE_INVALID_DO_NOT_FLASH').read_bytes());keydir=Path('work/local_signer');keydir.mkdir(exist_ok=True);privpath=keydir/'local_research_signer.pem'
if privpath.exists():key=serialization.load_pem_private_key(privpath.read_bytes(),password=None)
else:
 key=rsa.generate_private_key(public_exponent=65537,key_size=2048);privpath.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
# Alter only the bootstrap's built-in public modulus; do not disable any checks or change instructions.
pub=key.public_key();new_mod=format(pub.public_numbers().n,'0512X').encode('ascii');mod_offset=92+124176
assert len(new_mod)==512 and len(original[mod_offset:mod_offset+512])==512
b[mod_offset:mod_offset+512]=new_mod
boot_off,boot_size=struct.unpack_from('<II',b,76);boot_crc_at=boot_off+boot_size
struct.pack_into('<I',b,boot_crc_at,zlib.crc32(b[boot_off:boot_crc_at]))
# Directory and inner container unchanged relative to v2. Whole-container signature now uses a LOCAL research key.
sig_start=len(b)-260;b[sig_start:-4]=key.sign(bytes(b[:sig_start]),padding.PKCS1v15(),hashes.SHA256());pub.verify(bytes(b[sig_start:-4]),bytes(b[:sig_start]),padding.PKCS1v15(),hashes.SHA256())
dest=out/'n65_1.6.161_hangul_v3.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED';dest.write_bytes(b)
pubder=pub.public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
r={'status':'LOCAL_KEY_EXPERIMENT_NOT_FLASHING_APPROVED','candidate_sha256':hashlib.sha256(b).hexdigest(),'candidate_size':len(b),'local_rsa_public_key_sha256':hashlib.sha256(pubder).hexdigest(),'algorithm':'RSA2048_PKCS1v15_SHA256','local_signature_pass':True,'manufacturer_signature_pass':False,'bootstrap_instructions_changed':False,'bootstrap_public_modulus_changed':True,'bootstrap_crc_updated':True,'private_signer_generated_locally':True,'private_key_in_deliverables':False,'device_trust_of_bootstrap_verified':False,'device_storage_verified':False,'recovery_verified':False,'safe_to_flash':False,'note':'A local signature is not proof that the stock device will trust or execute this bootstrap. This artifact is for isolated verification only.'}
(out/'v3本地签名实验.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(r))
