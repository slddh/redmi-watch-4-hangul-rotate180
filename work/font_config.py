from pathlib import Path
import json,re
b=Path('work/vela_ap.bin').read_bytes()
print(json.dumps(b[1361700:1363300].decode('utf8',errors='replace'),ensure_ascii=True))
