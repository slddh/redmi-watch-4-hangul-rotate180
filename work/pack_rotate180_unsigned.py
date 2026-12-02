"""Package the verified N65 AP deltas and Hangul font as an unsigned offline image."""

import copy
import csv
import hashlib
import io
import json
import struct
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "韩文离线候选"
ORIGINAL = ROOT / "outputs" / "原始固件备份" / "lchz.watch.n65_v1.6.161_full_9fd4c846.bin"
ORIGINAL_SHA256 = "9fd4c84674c968640bb5f95c563f5232a4649ebacbab90597adfd74c9351a9c2"
V4 = OUT / "n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED"
DELTA_DIR = ROOT / "work" / "ap_flush_rotation"
DEST = OUT / "n65_1.6.161_hangul_rotate180_refresh_fix.bin.UNSIGNED_DO_NOT_FLASH"

AP = "/data/ota/app/vela_ap.bin"
FONT = "/system/font/MiSansW_Regular.ttf"
UPDATER_START, CONTAINER_START = 92, 447_640
DIRECTORY_CRC = 498_536
RESOURCE_START = DIRECTORY_CRC + 4
SIGNATURE_SIZE = 256
ENTRY_START, ENTRY_SIZE = 447_720, 128


def digest(data):
    return hashlib.sha256(data).hexdigest()


def u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


@dataclass(frozen=True)
class Entry:
    position: int
    kind: int
    name: str


def entries():
    with (ROOT / "outputs" / "container_entries.csv").open(encoding="utf-8-sig", newline="") as table:
        result = [Entry(int(row["entry_offset"]), int(row["type"]), row["name"])
                  for row in csv.DictReader(table)]
    assert len(result) == 397
    assert [row.position for row in result] == list(range(ENTRY_START, DIRECTORY_CRC, ENTRY_SIZE))
    return result


def read_member(archive):
    with zipfile.ZipFile(io.BytesIO(archive)) as zf:
        (info,) = zf.infolist()
        assert not info.is_dir()
        return info, zf.read(info)


def inspect(data, directory):
    assert zlib.crc32(data[UPDATER_START:CONTAINER_START - 4]) == u32(data, CONTAINER_START - 4)
    assert zlib.crc32(data[CONTAINER_START:DIRECTORY_CRC]) == u32(data, DIRECTORY_CRC)
    cursor = RESOURCE_START
    resources = {}
    totals = [0, 0]  # Firmware blobs, then system resources.
    largest_system_zip = 0
    for entry in directory:
        relative, size = struct.unpack_from("<II", data, entry.position + 4)
        assert CONTAINER_START + relative == cursor
        end = cursor + size
        assert end + 4 < len(data) - SIGNATURE_SIZE
        archive = data[cursor:end]
        _, raw = read_member(archive)
        assert zlib.crc32(raw) == u32(data, end), entry.name
        totals[entry.kind == 0] += len(raw)
        if entry.kind == 0:
            largest_system_zip = max(largest_system_zip, size)
        # Some encoded filenames have the same display text in the CSV.
        resources[entry] = archive
        cursor = end + 4
    assert zlib.crc32(data[CONTAINER_START:cursor]) == u32(data, cursor)
    assert cursor + 4 + SIGNATURE_SIZE + 4 == len(data)
    assert u32(data, 88) == cursor - CONTAINER_START
    assert tuple(totals) == struct.unpack_from("<II", data, CONTAINER_START + 72)
    return resources, totals, largest_system_zip


def corrected_ap(raw, manifest):
    assert digest(raw) == manifest["base_ap_sha256"]
    patched = bytearray(raw)
    last_end = 0
    for delta in sorted(manifest["deltas"], key=lambda item: int(item["offset"], 16)):
        start = int(delta["offset"], 16)
        end = start + delta["size"]
        replacement_path = DELTA_DIR / Path(delta["file"]).name
        replacement = replacement_path.read_bytes()
        assert last_end <= start < end <= len(raw)
        assert len(replacement) == end - start
        assert digest(raw[start:end]) == delta["before_sha256"]
        assert digest(replacement) == delta["after_sha256"]
        patched[start:end] = replacement
        last_end = end
    assert len(patched) == len(raw) and digest(patched) == manifest["patched_ap_sha256"]
    return bytes(patched)


def compress(template, raw):
    info, _ = read_member(template)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=info.compress_type, compresslevel=9) as zf:
        zf.writestr(copy.copy(info), raw, compresslevel=9)
    return output.getvalue()


def assemble(base, directory, resources):
    image = bytearray(base[:RESOURCE_START])
    sizes = [0, 0]
    for entry in directory:
        archive = resources[entry]
        _, raw = read_member(archive)
        struct.pack_into("<II", image, entry.position + 4, len(image) - CONTAINER_START, len(archive))
        image.extend(archive)
        image.extend(struct.pack("<I", zlib.crc32(raw)))
        sizes[entry.kind == 0] += len(raw)
    struct.pack_into("<II", image, CONTAINER_START + 72, *sizes)
    struct.pack_into("<I", image, 88, len(image) - CONTAINER_START)
    struct.pack_into("<I", image, DIRECTORY_CRC, zlib.crc32(image[CONTAINER_START:DIRECTORY_CRC]))
    image.extend(struct.pack("<I", zlib.crc32(image[CONTAINER_START:])))
    image.extend(bytes(SIGNATURE_SIZE))  # Keep the format's slot empty.
    image.extend(base[-4:])
    return bytes(image)


def save_exact(path, data):
    if path.exists():
        assert path.read_bytes() == data, path
        return
    with path.open("xb") as target:
        target.write(data)


def main():
    original = ORIGINAL.read_bytes()
    v4 = V4.read_bytes()
    manifest = json.loads((DELTA_DIR / "ap_flush_delta.json").read_text(encoding="utf-8"))
    assert digest(original) == ORIGINAL_SHA256
    assert digest(v4) == manifest["v4_package_sha256"]
    directory = entries()
    (ap_entry,) = (entry for entry in directory if entry.name == AP)
    (font_entry,) = (entry for entry in directory if entry.name == FONT)
    stock, _, _ = inspect(original, directory)
    previous, _, _ = inspect(v4, directory)
    assert previous[ap_entry] == stock[ap_entry]
    updated_ap = corrected_ap(read_member(stock[ap_entry])[1], manifest)
    font = read_member(previous[font_entry])[1]
    assert digest(font) == manifest["preserved_hangul_font_sha256"]
    resources = dict(stock)
    resources[ap_entry] = compress(stock[ap_entry], updated_ap)
    resources[font_entry] = previous[font_entry]
    candidate = assemble(original, directory, resources)

    rebuilt, totals, largest_zip = inspect(candidate, directory)
    assert rebuilt == resources
    changed = sorted(entry.name for entry, old in stock.items() if rebuilt[entry] != old)
    assert changed == sorted((AP, FONT))
    assert read_member(rebuilt[ap_entry])[1] == updated_ap
    assert read_member(rebuilt[font_entry])[1] == font
    assert candidate[UPDATER_START:CONTAINER_START] == original[UPDATER_START:CONTAINER_START]
    assert candidate[-260:-4] == bytes(SIGNATURE_SIZE)
    assert u32(candidate, 68) == totals[0] + largest_zip == u32(original, 68)

    save_exact(DEST, candidate)
    assert digest(DEST.read_bytes()) == digest(candidate)
    report = {
        "file": DEST.name,
        "status": "UNSIGNED_OFFLINE_IMAGE_DO_NOT_FLASH",
        "sha256": digest(candidate),
        "size_bytes": len(candidate),
        "stock_sha256": ORIGINAL_SHA256,
        "original_updater_byte_identical": True,
        "signature_slot_empty": True,
        "resources_verified": len(rebuilt),
        "unchanged_compressed_resources": len(rebuilt) - len(changed),
        "changed_resources": changed,
        "corrected_ap_sha256": digest(updated_ap),
        "hangul_font_matches_v4": True,
        "hangul_font_sha256": digest(font),
        "directory_and_container_crc_valid": True,
        "free_space_field_bytes": u32(candidate, 68),
        "device_tested": False,
    }
    output = json.dumps(report, ensure_ascii=True, indent=2) + "\n"
    save_exact(OUT / "180度刷新修复_离线封包验证.json", output.encode("utf-8"))
    print(output, end="")


if __name__ == "__main__":
    main()
