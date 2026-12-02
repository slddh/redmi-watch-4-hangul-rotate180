from pathlib import Path
import struct
b=Path('work/vela_ap.bin').read_bytes();print('MTD_OPS',[(hex(o),hex(struct.unpack_from('<I',b,o)[0])) for o in range(0x20aeac,0x20aed4,4)])
