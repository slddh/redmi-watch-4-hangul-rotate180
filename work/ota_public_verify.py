from pathlib import Path
import re,struct,collections,json
b=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()[92:447636]
for o in [124002,124019,124152,124176,124742,124776]:
 refs=[]
 for base in [0xc080000,0x2c080000,0x2c0e0000,0xc000000]:
  needle=struct.pack('<I',base+o)
  refs.extend((hex(base),hex(m.start())) for m in re.finditer(re.escape(needle),b))
 print('XREF',o,refs)
key=b[124176:124176+512];print('KEY_IS_HEX',bool(re.fullmatch(rb'[0-9a-fA-F]{512}',key)))
if re.fullmatch(rb'[0-9a-fA-F]{512}',key):
 from cryptography.hazmat.primitives.asymmetric import rsa
 from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
 n=int(key,16);pub=rsa.RSAPublicNumbers(65537,n).public_key();Path('work/ota_public_key.pem').write_bytes(pub.public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo));print('PUBLIC_MODULUS_BITS',n.bit_length())
 raw=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes();sig=raw[-260:-4]
 for endian in ['big','little']:
  x=pow(int.from_bytes(sig,endian),65537,n).to_bytes(256,'big');print('RSA_DECODE',endian,x[:8].hex(),x[-64:].hex())
