# -*- coding: utf-8 -*-
"""独立验证本地研究密钥签名的 180° 修复固件。

只读校验：文件哈希、RSA 签名（本地通过/篡改拒止/原厂失败）、容器 CRC 与 397 条目、
组件差异（仅 AP + 字体）、AP 差分与哈希、韩文字体 cmap 覆盖、公钥一致性。

运行：python outputs/接手续办_20261201/verify_signed_firmware.py
输出：outputs/接手续办_20261201/local_key_signed/固件验证报告.json
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import struct
import subprocess
import tempfile
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "接手续办_20261201" / "local_key_signed"
WORK = ROOT / "work"

TARGET = OUT / "n65_1.6.161_hangul_rotate180_refresh_fix.bin.LOCAL_KEY_SIGNED_NOT_DEVICE_VERIFIED"
STOCK = ROOT / "outputs" / "原始固件备份" / "lchz.watch.n65_v1.6.161_full_9fd4c846.bin"
PUB = OUT / "local_research_public.pem"
PUB_DER = OUT / "local_research_public.der"
SIG = OUT / "local_research_signature.bin"
STOCK_PUB = WORK / "ota_public_key.pem"
CSV = ROOT / "outputs" / "container_entries.csv"
DELTA_JSON = WORK / "ap_flush_rotation" / "ap_flush_delta.json"

TARGET_SHA = "e5e3bb9a8b8babbb70ae529b7bace124866be681e58fbd6bcdf07cb0d614b679"
STOCK_SHA = "9fd4c84674c968640bb5f95c563f5232a4649ebacbab90597adfd74c9351a9c2"
PUB_DER_SHA = "5dfe10cdd90db25565840d604676be22636ee9e4b9657c7e2195f82260384467"
AP_SHA = "fb3f93bfe608e3637dcfcd7365447e050b6f8d3be2d226cfd1db9593bc5a3088"
FONT_SHA = "ffdee5f5b455f4f9bca5934fb591bf8c8052a03da15df5c14e9890f3830de882"

UPDATER_START, CONTAINER_START = 92, 447_640
DIRECTORY_CRC, RESOURCE_START = 498_536, 498_540
SIGNATURE_SIZE, ENTRY_START, ENTRY_SIZE = 256, 447_720, 128
MOD_OFFSET, MOD_SIZE = 92 + 124176, 512
AP, FONT = "/data/ota/app/vela_ap.bin", "/system/font/MiSansW_Regular.ttf"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def read_member(archive: bytes) -> tuple[zipfile.ZipInfo, bytes]:
    with zipfile.ZipFile(io.BytesIO(archive)) as zf:
        (info,) = zf.infolist()
        assert not info.is_dir()
        return info, zf.read(info)


@dataclass(frozen=True)
class Entry:
    position: int
    kind: int
    name: str


def load_entries() -> list[Entry]:
    with CSV.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    result = [Entry(int(r["entry_offset"]), int(r["type"]), r["name"]) for r in rows]
    assert len(result) == 397
    assert [e.position for e in result] == list(range(ENTRY_START, DIRECTORY_CRC, ENTRY_SIZE))
    return result


def inspect_container(data: bytes, directory: list[Entry]) -> tuple[dict[Entry, bytes], tuple[int, int]]:
    assert zlib.crc32(data[UPDATER_START:CONTAINER_START - 4]) == u32(data, CONTAINER_START - 4)
    assert zlib.crc32(data[CONTAINER_START:DIRECTORY_CRC]) == u32(data, DIRECTORY_CRC)
    cursor = RESOURCE_START
    # 用 Entry（含 position）作唯一键：目录里有非 ASCII 路径解码后重名，不能用 name 去重。
    resources: dict[Entry, bytes] = {}
    totals = [0, 0]
    for entry in directory:
        relative, size = struct.unpack_from("<II", data, entry.position + 4)
        assert CONTAINER_START + relative == cursor, entry.name
        end = cursor + size
        assert end + 4 < len(data) - SIGNATURE_SIZE
        archive = data[cursor:end]
        _, raw = read_member(archive)
        assert zlib.crc32(raw) == u32(data, end), entry.name
        totals[entry.kind == 0] += len(raw)
        resources[entry] = archive
        cursor = end + 4
    assert zlib.crc32(data[CONTAINER_START:cursor]) == u32(data, cursor)
    assert cursor + 4 + SIGNATURE_SIZE + 4 == len(data)
    assert u32(data, 88) == cursor - CONTAINER_START
    assert tuple(totals) == struct.unpack_from("<II", data, CONTAINER_START + 72)
    return resources, (totals[0], totals[1])


def openssl_verify(data_path: Path, pub: Path, sig: Path) -> bool:
    proc = subprocess.run(
        ["openssl", "dgst", "-sha256", "-verify", str(pub), "-signature", str(sig), str(data_path)],
        capture_output=True, text=True,
    )
    return proc.returncode == 0


def main() -> None:
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"item": name, "passed": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    for path in (TARGET, STOCK, PUB, PUB_DER, SIG, STOCK_PUB, CSV, DELTA_JSON):
        assert path.is_file(), f"missing {path}"

    target = TARGET.read_bytes()
    stock = STOCK.read_bytes()
    check("镜像 SHA-256", digest(target) == TARGET_SHA, TARGET_SHA)
    check("镜像大小", len(target) == 53_047_840, str(len(target)))
    check("原厂基线 SHA-256", digest(stock) == STOCK_SHA, STOCK_SHA)
    check("公钥 DER 与 v4 一致", digest(PUB_DER.read_bytes()) == PUB_DER_SHA, PUB_DER_SHA)
    check("签名长度", len(SIG.read_bytes()) == 256, str(len(SIG.read_bytes())))
    check("签名槽非空", any(target[-260:-4]), f"nonzero={sum(1 for x in target[-260:-4] if x)}/256")
    check("外层魔数", target[:4].hex() == "605a5a7e", target[:4].hex())

    directory = load_entries()
    check("容器条目数", len(directory) == 397, str(len(directory)))

    # bootstrap CRC + modulus replacement scope
    boot_off, boot_size = struct.unpack_from("<II", target, 76)
    boot_crc_at = boot_off + boot_size
    check("bootstrap CRC", zlib.crc32(target[boot_off:boot_crc_at]) == u32(target, boot_crc_at), "valid")
    mod = target[MOD_OFFSET:MOD_OFFSET + MOD_SIZE]
    check("bootstrap 公钥模数已替换", mod != stock[MOD_OFFSET:MOD_OFFSET + MOD_SIZE], "differs from stock")
    check("bootstrap 指令区未改", (
        target[92:MOD_OFFSET] + target[MOD_OFFSET + MOD_SIZE:CONTAINER_START - 4]
        == stock[92:MOD_OFFSET] + stock[MOD_OFFSET + MOD_SIZE:CONTAINER_START - 4]
    ), "identical except 512-byte modulus")

    resources, totals = inspect_container(target, directory)
    stock_resources, _ = inspect_container(stock, directory)
    check("397 条目 ZIP/CRC 全通过", len(resources) == 397, str(len(resources)))
    check("空间字段一致", u32(target, 68) == u32(stock, 68), str(u32(target, 68)))

    changed = sorted(e.name for e in directory if resources[e] != stock_resources[e])
    check("仅 2 个资源改动", changed == sorted([AP, FONT]), ", ".join(changed))

    ap_entry = next(e for e in directory if e.name == AP)
    font_entry = next(e for e in directory if e.name == FONT)
    ap_raw = read_member(resources[ap_entry])[1]
    font_raw = read_member(resources[font_entry])[1]
    check("AP 解压哈希", digest(ap_raw) == AP_SHA, AP_SHA)
    check("字体解压哈希", digest(font_raw) == FONT_SHA, FONT_SHA)

    manifest = json.loads(DELTA_JSON.read_text(encoding="utf-8"))
    base_ap = read_member(stock_resources[ap_entry])[1]
    patched = bytearray(base_ap)
    last = 0
    for delta in sorted(manifest["deltas"], key=lambda x: int(x["offset"], 16)):
        start = int(delta["offset"], 16)
        end = start + delta["size"]
        repl = (WORK / "ap_flush_rotation" / Path(delta["file"]).name).read_bytes()
        assert last <= start < end <= len(patched)
        assert digest(base_ap[start:end]) == delta["before_sha256"]
        assert digest(repl) == delta["after_sha256"]
        patched[start:end] = repl
        last = end
    check("AP 5 段差分重建一致", bytes(patched) == ap_raw, f"{len(manifest['deltas'])} deltas verified")

    # Font cmap coverage
    from fontTools.ttLib import TTFont
    font = TTFont(io.BytesIO(font_raw))
    cmap = set()
    for table in font["cmap"].tables:
        if table.isUnicode():
            cmap.update(code for code, g in table.cmap.items() if g != ".notdef")
    modern = sum(1 for c in range(0xAC00, 0xD7A4) if c in cmap)
    compat = sum(1 for c in range(0x3130, 0x3190) if c in cmap)
    hanzi = sum(1 for c in range(0x4E00, 0xA000) if c in cmap)
    check("现代韩文音节覆盖", modern == 11172, f"{modern}/11172")
    check("兼容字母覆盖", compat == 93, f"{compat}/93")
    check("中文基本区保留", hanzi >= 20976, f"{hanzi}/20992")
    check("字体映射总数", len(cmap) >= 40679, str(len(cmap)))

    # Signatures
    with tempfile.TemporaryDirectory(prefix="n65-verify-") as tmp:
        td = Path(tmp)
        prefix = td / "prefix.bin"
        prefix.write_bytes(target[:-260])
        check("本地研究密钥验签", openssl_verify(prefix, PUB, SIG), "Verified OK")
        check("原厂公钥验签（预期失败）", not openssl_verify(prefix, STOCK_PUB, SIG), "rejected as expected")
        bad = bytearray(target)
        bad[0] ^= 1
        prefix.write_bytes(bytes(bad[:-260]))
        check("单字节篡改拒止", not openssl_verify(prefix, PUB, SIG), "rejected")

    report = {
        "target": str(TARGET.relative_to(ROOT)),
        "target_sha256": digest(target),
        "all_checks_passed": all(c["passed"] for c in checks),
        "checks": checks,
        "signing_scope_note": (
            "本地研究密钥验签通过仅证明镜像完整性与电脑端可核验；"
            "手表 OTA 信任内置厂商公钥，本地密钥不在其信任链内。"
        ),
        "device_tested": False,
        "safe_to_flash_confirmed": False,
    }
    dest = OUT / "固件验证报告.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nall_checks_passed={report['all_checks_passed']}")
    print(f"report={dest}")


if __name__ == "__main__":
    main()
