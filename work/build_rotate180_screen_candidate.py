from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
import struct
import sys
import zipfile
import zlib
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.exceptions import InvalidSignature

ROOT = Path.cwd()
OUT = ROOT / "outputs" / "韩文离线候选"
V4 = OUT / "n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED"
DEST = OUT / "n65_1.6.161_hangul_v5_rotate180_screen_only.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED_TOUCH_UNMAPPED"
REPORT = OUT / "v5显示旋转离线候选审计.json"
ORIGINAL = Path(r"C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin")
AP_REFERENCE = ROOT / "work" / "vela_ap.bin"
ROWS_FILE = ROOT / "outputs" / "container_entries.csv"
KEY_FILE = ROOT / "work" / "local_signer" / "local_research_signer.pem"

BASE = 447640
TABLE_END = 498536
DATA_START = 498540
AP_NAME = "/data/ota/app/vela_ap.bin"
FONT_NAME = "/system/font/MiSansW_Regular.ttf"
PATCH_OFFSET = 0x426A8
OLD_MOVW = bytes.fromhex("44 f2 08 10")
NEW_MOVW = bytes.fromhex("44 f2 2c 10")
PUBLIC_MODULUS_OFFSET = 92 + 124176

assert not DEST.exists(), f"Refusing to overwrite existing candidate: {DEST}"
v4 = V4.read_bytes()
original = ORIGINAL.read_bytes()
ap_reference = AP_REFERENCE.read_bytes()
rows = list(csv.DictReader(ROWS_FILE.open(encoding="utf-8-sig", newline="")))
for row in rows:
    row["entry_offset"] = int(row["entry_offset"])
    row["type"] = int(row["type"])

assert len(rows) == 397
assert zlib.crc32(v4[BASE:TABLE_END]) == struct.unpack_from("<I", v4, TABLE_END)[0]
assert zlib.crc32(v4[92:BASE - 4]) == struct.unpack_from("<I", v4, BASE - 4)[0]

def member_for(package: bytes, row: dict) -> tuple[bytes, bytes, zipfile.ZipInfo]:
    rel_off, packed_size = struct.unpack_from("<II", package, row["entry_offset"] + 4)
    packed_off = BASE + rel_off
    packed = package[packed_off:packed_off + packed_size]
    with zipfile.ZipFile(io.BytesIO(packed)) as zf:
        infos = zf.infolist()
        assert len(infos) == 1
        info = infos[0]
        raw = zf.read(info)
    external_crc = struct.unpack_from("<I", package, packed_off + packed_size)[0]
    assert zlib.crc32(raw) == external_crc
    return packed, raw, info

ap_row = next(r for r in rows if r["name"] == AP_NAME)
font_row = next(r for r in rows if r["name"] == FONT_NAME)
ap_packed_v4, ap_raw_v4, ap_info = member_for(v4, ap_row)
_, font_raw_v4, _ = member_for(v4, font_row)
assert ap_raw_v4 == ap_reference, "v4 AP differs from the audited original AP"
assert ap_raw_v4[PATCH_OFFSET:PATCH_OFFSET + 4] == OLD_MOVW

# Confirm the targeted ARM Thumb instruction decodes to the expected immediate.
try:
    sys.path.insert(0, str(ROOT / "work" / "analysis_deps"))
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
except ImportError as exc:
    raise RuntimeError("Capstone is required to validate the Thumb patch") from exc
decoder = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
old_ins = list(decoder.disasm(ap_raw_v4[PATCH_OFFSET:PATCH_OFFSET + 4], 0x0C100000 + PATCH_OFFSET | 1, count=1))
assert len(old_ins) == 1 and old_ins[0].mnemonic == "movw" and "#0x4108" in old_ins[0].op_str, old_ins

ap_raw_new = bytearray(ap_raw_v4)
ap_raw_new[PATCH_OFFSET:PATCH_OFFSET + 4] = NEW_MOVW
new_ins = list(decoder.disasm(ap_raw_new[PATCH_OFFSET:PATCH_OFFSET + 4], 0x0C100000 + PATCH_OFFSET | 1, count=1))
assert len(new_ins) == 1 and new_ins[0].mnemonic == "movw" and "#0x412c" in new_ins[0].op_str, new_ins

inner = io.BytesIO()
with zipfile.ZipFile(io.BytesIO(ap_packed_v4)) as zin:
    ap_members = zin.infolist()
    assert len(ap_members) == 1
    member_info = copy.copy(ap_members[0])
    with zipfile.ZipFile(inner, "w") as zout:
        zout.writestr(member_info, bytes(ap_raw_new))
ap_packed_new = inner.getvalue()
with zipfile.ZipFile(io.BytesIO(ap_packed_new)) as zf:
    assert zf.testzip() is None
    assert zf.read(zf.infolist()[0]) == ap_raw_new

entries = {}
raw_sizes = {0: 0, 1: 0}
buf = bytearray(v4[:DATA_START])
for row in rows:
    _, raw, _ = member_for(v4, row)
    packed, raw_out = (ap_packed_new, bytes(ap_raw_new)) if row is ap_row else (member_for(v4, row)[0], raw)
    assert len(zipfile.ZipFile(io.BytesIO(packed)).infolist()) == 1
    off = len(buf)
    struct.pack_into("<II", buf, row["entry_offset"] + 4, off - BASE, len(packed))
    buf.extend(packed)
    buf.extend(struct.pack("<I", zlib.crc32(raw_out)))
    raw_sizes[int(row["type"] != 0)] += len(raw_out)
    entries[row["entry_offset"]] = {"packed": packed, "raw": raw_out}

struct.pack_into("<II", buf, BASE + 72, raw_sizes[1], raw_sizes[0])
struct.pack_into("<I", buf, 88, len(buf) - BASE)
struct.pack_into("<I", buf, TABLE_END, zlib.crc32(buf[BASE:TABLE_END]))
inner_crc_offset = len(buf)
buf.extend(struct.pack("<I", zlib.crc32(buf[BASE:])))
buf.extend(v4[-260:-4])  # retain the local-signature slot
buf.extend(v4[-4:])

# A no-op rebuild must be byte exact before applying a changed package member.
assert len(buf) == len(v4) + len(ap_packed_new) - len(ap_packed_v4)

key = serialization.load_pem_private_key(KEY_FILE.read_bytes(), password=None)
assert isinstance(key, rsa.RSAPrivateKey)
sig_start = len(buf) - 260
buf[sig_start:-4] = key.sign(bytes(buf[:sig_start]), padding.PKCS1v15(), hashes.SHA256())
key.public_key().verify(bytes(buf[sig_start:-4]), bytes(buf[:sig_start]), padding.PKCS1v15(), hashes.SHA256())

candidate = bytes(buf)
assert zlib.crc32(candidate[BASE:TABLE_END]) == struct.unpack_from("<I", candidate, TABLE_END)[0]
assert zlib.crc32(candidate[BASE:inner_crc_offset]) == struct.unpack_from("<I", candidate, inner_crc_offset)[0]
boot_off, boot_size = struct.unpack_from("<II", candidate, 76)
assert zlib.crc32(candidate[boot_off:boot_off + boot_size]) == struct.unpack_from("<I", candidate, boot_off + boot_size)[0]
assert struct.unpack_from("<II", candidate, BASE + 72) == (raw_sizes[1], raw_sizes[0])
assert struct.unpack_from("<I", candidate, 88)[0] == len(candidate) - 264 - BASE

changed = []
for row in rows:
    packed_v4, raw_v4, _ = member_for(v4, row)
    packed_new, raw_new, _ = member_for(candidate, row)
    assert raw_new == entries[row["entry_offset"]]["raw"]
    if raw_new != raw_v4:
        changed.append(row["name"])
assert changed == [AP_NAME], changed
assert member_for(candidate, font_row)[1] == font_raw_v4  # Korean font is byte-identical to v4.
assert sum(a != b for a, b in zip(ap_raw_v4, ap_raw_new)) == 1
assert ap_raw_v4[PATCH_OFFSET + 2] != ap_raw_new[PATCH_OFFSET + 2]

modulus = int(original[PUBLIC_MODULUS_OFFSET:PUBLIC_MODULUS_OFFSET + 512], 16)
factory_key = rsa.RSAPublicNumbers(65537, modulus).public_key()
try:
    factory_key.verify(candidate[-260:-4], candidate[:-260], padding.PKCS1v15(), hashes.SHA256())
    factory_signature_valid = True
except InvalidSignature:
    factory_signature_valid = False

OUT.mkdir(parents=True, exist_ok=True)
DEST.write_bytes(candidate)
report = {
    "status": "OFFLINE_SCREEN_ROTATION_CANDIDATE_TOUCH_UNMAPPED_DEVICE_UNVERIFIED",
    "file": DEST.name,
    "size_bytes": len(candidate),
    "sha256": hashlib.sha256(candidate).hexdigest(),
    "base_candidate": V4.name,
    "base_v4_sha256": hashlib.sha256(v4).hexdigest(),
    "target_resource": AP_NAME,
    "patch": {
        "raw_offset": f"0x{PATCH_OFFSET:06x}",
        "old_instruction": "movw r0, #0x4108",
        "new_instruction": "movw r0, #0x412c",
        "meaning_from_lvgl_8_3_11_layout": "enable sw_rotate and set rotated=LV_DISP_ROT_180 while preserving antialiasing and dpi bits",
        "instruction_bytes_changed": 1,
    },
    "changed_unpacked_resources_vs_v4": changed,
    "korean_font_unchanged_vs_v4": True,
    "local_signature_valid": True,
    "factory_signature_valid": factory_signature_valid,
    "crc_checks": {
        "all_397_entry_zip_and_external_crc": True,
        "directory_crc": True,
        "inner_container_crc": True,
        "bootstrap_crc": True,
    },
    "touch_coordinates_rotated": False,
    "device_rotation_tested": False,
    "device_flash_authorized_or_performed": False,
    "safe_to_flash": False,
    "limitation": "LVGL 8.3.11 display rotation path does not itself remap input coordinates. This candidate targets the AP LVGL display driver default only; touch, boot/factory screens, and non-LVGL screens are not changed or validated.",
}
REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in report.items() if k not in ("crc_checks",)}, ensure_ascii=False, indent=2))
