# -*- coding: utf-8 -*-
"""Redmi Watch 4（n65，国行 1.6.161）独立核验公共辅助模块。"""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import struct
import sys
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path

# 工作区根目录与独立输出目录
WORKSPACE_ROOT = Path(
    r"C:\Users\HU\Documents\Codex\2026-10-20\referenced-chatgpt-conversation-this-is-an-3"
)
AUDIT_ROOT = WORKSPACE_ROOT / "outputs" / "独立核验_20261127"
SCRIPTS_DIR = AUDIT_ROOT / "scripts"
REPORTS_DIR = AUDIT_ROOT / "reports"
ARTIFACTS_DIR = AUDIT_ROOT / "artifacts"

# 引入本地离线反汇编与 ARM 仿真依赖（Unicorn / Capstone）
ANALYSIS_DEPS = WORKSPACE_ROOT / "work" / "analysis_deps"
if str(ANALYSIS_DEPS) not in sys.path:
    sys.path.insert(0, str(ANALYSIS_DEPS))

# 四个待独立核验的固件路径
PACKAGES = {
    "stock": WORKSPACE_ROOT
    / "outputs"
    / "原始固件备份"
    / "lchz.watch.n65_v1.6.161_full_9fd4c846.bin",
    "v4": WORKSPACE_ROOT
    / "outputs"
    / "韩文离线候选"
    / "n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED",
    "v5": WORKSPACE_ROOT
    / "outputs"
    / "韩文离线候选"
    / "n65_1.6.161_hangul_v5_rotate180.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED",
    "fix": WORKSPACE_ROOT
    / "outputs"
    / "韩文离线候选"
    / "n65_1.6.161_hangul_rotate180_refresh_fix.bin.UNSIGNED_DO_NOT_FLASH",
}

# 容器固定结构常量（将由解析函数逐字段断言验证）
OUTER_MAGIC = b"\x60\x5a\x5a\x7e"
INNER_MAGIC = b"\x5a\x5a\x5a\x7e"
UPDATER_START = 92
CONTAINER_START = 447_640
ENTRY_START = 447_720
ENTRY_SIZE = 128
ENTRY_COUNT = 397
DIRECTORY_CRC_OFFSET = 498_536
RESOURCE_START = DIRECTORY_CRC_OFFSET + 4
SIGNATURE_SIZE = 256
TRAILER_SIZE = 4
RSA_MODULUS_UPDATER_OFFSET = 124_176

# AP / 屏幕常用常量
AP_PATH = b"/data/ota/app/vela_ap.bin"
FACTORY_PATH = b"/data/ota/app/vela_factory.bin"
BL_PATH = b"/data/ota/boot/vela_bl.bin"
NFC_PATH = b"/data/ota/nfc/sn100.esfwu"
FONT_REGULAR_PATH = b"/system/font/MiSansW_Regular.ttf"
FONT_MEDIUM_PATH = b"/system/font/MiSansW_Medium.ttf"
FONT_DEMIBOLD_PATH = b"/system/font/MiSansW_Demibold.ttf"
STARTUP_LOGO_PATH = b"/system/image/miui_logo.bin"

AP_IMAGE_BASE = 0x0C100000
AP_DATA_ALIAS = 0x3BFF1C2C
SCREEN_WIDTH = 390
SCREEN_HEIGHT = 450


@dataclass(frozen=True)
class RawContainerEntry:
    """使用容器索引、条目偏移与原始名称字节作为唯一标识的目录记录。"""

    index: int
    entry_offset: int
    entry_type: int
    entry_opt: int
    rel_offset: int
    comp_size: int
    raw_name: bytes

    @property
    def is_firmware(self) -> bool:
        return bool(self.entry_opt & 0x40)

    @property
    def key(self) -> tuple[int, int, bytes]:
        return (self.index, self.entry_offset, self.raw_name)

    @property
    def utf8_replace(self) -> str:
        return self.raw_name.decode("utf-8", errors="replace")

    @property
    def gbk_display(self) -> str:
        return self.raw_name.decode("gbk", errors="replace")


def sha256_bytes(data: bytes) -> str:
    """计算字节串的小写十六进制 SHA-256。"""
    return hashlib.sha256(data).hexdigest()


def u32(data: bytes, offset: int) -> int:
    """读取 32 位小端无符号整数。"""
    return struct.unpack_from("<I", data, offset)[0]


def llvm_tool(name: str) -> str:
    """定位 LLVM 工具链可执行文件。"""
    found = shutil.which(name)
    if found:
        return found
    candidate = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "LLVM" / "bin" / f"{name}.exe"
    if not candidate.exists():
        raise FileNotFoundError(f"未找到 LLVM 工具: {name}")
    return str(candidate)


def ensure_dirs() -> None:
    """确保独立交付目录存在。"""
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


def write_json(path: Path, payload: object) -> None:
    """以统一格式写出 UTF-8 JSON 文件。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_single_zip_member(archive_bytes: bytes) -> tuple[zipfile.ZipInfo, bytes]:
    """读取单成员 ZIP 压缩块并返回 ZipInfo 与解压字节。"""
    with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as zf:
        infos = zf.infolist()
        if len(infos) != 1 or infos[0].is_dir():
            raise ValueError(f"ZIP 成员异常: count={len(infos)}")
        info = infos[0]
        raw = zf.read(info)
        return info, raw


def parse_container_from_bytes(data: bytes) -> dict:
    """不依赖外部 CSV，直接从完整固件二进制独立解析与校验容器结构。"""
    if data[:4] != OUTER_MAGIC:
        raise ValueError(f"外层魔数不匹配: {data[:4].hex()}")
    if data[CONTAINER_START : CONTAINER_START + 4] != INNER_MAGIC:
        raise ValueError(f"内容器魔数不匹配: {data[CONTAINER_START:CONTAINER_START + 4].hex()}")

    version_bytes = data[4:44].split(b"\x00", 1)[0]
    free_space_field = u32(data, 68)
    inner_size_field = u32(data, 88)

    updater_bytes = data[UPDATER_START : CONTAINER_START - 4]
    updater_crc_stored = u32(data, CONTAINER_START - 4)
    updater_crc_actual = zlib.crc32(updater_bytes) & 0xFFFFFFFF

    dir_crc_stored = u32(data, DIRECTORY_CRC_OFFSET)
    dir_crc_actual = zlib.crc32(data[CONTAINER_START:DIRECTORY_CRC_OFFSET]) & 0xFFFFFFFF

    header_fw_raw_total, header_res_raw_total = struct.unpack_from("<II", data, CONTAINER_START + 72)

    entries: list[RawContainerEntry] = []
    entry_records: list[dict] = []
    archives: dict[tuple[int, int, bytes], bytes] = {}
    unpacked_map: dict[tuple[int, int, bytes], bytes] = {}

    cursor = RESOURCE_START
    computed_totals = [0, 0]  # [固件类总解压长度 (opt&0x40), 系统资源类总解压长度]
    largest_system_zip = 0
    all_in_bounds = True
    all_zip_crc_ok = True
    all_ext_crc_ok = True

    for idx in range(ENTRY_COUNT):
        pos = ENTRY_START + idx * ENTRY_SIZE
        entry_type, entry_opt, rel_off, comp_size = struct.unpack_from("<HHII", data, pos)
        raw_name = data[pos + 12 : pos + ENTRY_SIZE].split(b"\x00", 1)[0]
        entry = RawContainerEntry(
            index=idx,
            entry_offset=pos,
            entry_type=entry_type,
            entry_opt=entry_opt,
            rel_offset=rel_off,
            comp_size=comp_size,
            raw_name=raw_name,
        )
        entries.append(entry)

        start = CONTAINER_START + rel_off
        end = start + comp_size
        in_bounds = (start == cursor) and (end + 4 <= len(data) - SIGNATURE_SIZE - TRAILER_SIZE)
        if not in_bounds:
            all_in_bounds = False

        archive = data[start:end]
        ext_crc_stored = u32(data, end)
        info, raw = read_single_zip_member(archive)
        raw_crc = zlib.crc32(raw) & 0xFFFFFFFF
        zip_crc_ok = (info.CRC & 0xFFFFFFFF) == raw_crc and info.file_size == len(raw)
        ext_crc_ok = ext_crc_stored == raw_crc

        if not zip_crc_ok:
            all_zip_crc_ok = False
        if not ext_crc_ok:
            all_ext_crc_ok = False

        computed_totals[0 if entry.is_firmware else 1] += len(raw)
        if not entry.is_firmware and comp_size > largest_system_zip:
            largest_system_zip = comp_size

        archives[entry.key] = archive
        unpacked_map[entry.key] = raw
        entry_records.append(
            {
                "index": idx,
                "entry_offset": pos,
                "type": entry_type,
                "opt": entry_opt,
                "is_firmware": entry.is_firmware,
                "rel_offset": rel_off,
                "comp_size": comp_size,
                "raw_size": len(raw),
                "raw_name_hex": raw_name.hex(),
                "utf8_replace": entry.utf8_replace,
                "gbk_display": entry.gbk_display,
                "zip_crc_ok": zip_crc_ok,
                "ext_crc_ok": ext_crc_ok,
                "archive_sha256": sha256_bytes(archive),
                "raw_sha256": sha256_bytes(raw),
            }
        )
        cursor = end + 4

    inner_crc_stored = u32(data, cursor)
    inner_crc_actual = zlib.crc32(data[CONTAINER_START:cursor]) & 0xFFFFFFFF
    sig_start = cursor + 4
    sig_end = sig_start + SIGNATURE_SIZE
    signature = data[sig_start:sig_end]
    trailer = data[sig_end:]

    return {
        "file_size": len(data),
        "sha256": sha256_bytes(data),
        "outer_magic_hex": data[:4].hex(),
        "version_ascii": version_bytes.decode("ascii", errors="replace"),
        "free_space_field_bytes": free_space_field,
        "free_space_matches_fw_plus_largest_sys_zip": free_space_field == computed_totals[0] + largest_system_zip,
        "largest_system_zip_bytes": largest_system_zip,
        "inner_size_field_bytes": inner_size_field,
        "inner_size_matches_cursor": inner_size_field == (cursor - CONTAINER_START),
        "updater_offset": UPDATER_START,
        "updater_size": len(updater_bytes),
        "updater_sha256": sha256_bytes(updater_bytes),
        "updater_crc_ok": updater_crc_stored == updater_crc_actual,
        "directory_crc_ok": dir_crc_stored == dir_crc_actual,
        "inner_container_crc_ok": inner_crc_stored == inner_crc_actual,
        "entry_count": len(entries),
        "all_in_bounds": all_in_bounds,
        "all_zip_crc_ok": all_zip_crc_ok,
        "all_ext_crc_ok": all_ext_crc_ok,
        "header_totals": [header_fw_raw_total, header_res_raw_total],
        "computed_totals": computed_totals,
        "totals_match": [header_fw_raw_total, header_res_raw_total] == computed_totals,
        "signed_range_end_exclusive": sig_start,
        "signature_offset": sig_start,
        "signature_size": len(signature),
        "signature_is_all_zero": signature == bytes(SIGNATURE_SIZE),
        "trailer_hex": trailer.hex(),
        "entries": entries,
        "entry_records": entry_records,
        "archives": archives,
        "unpacked_map": unpacked_map,
        "updater_bytes": updater_bytes,
        "signature_bytes": signature,
    }


def find_single_entry_bytes(parsed: dict, raw_name: bytes) -> tuple[RawContainerEntry, bytes, bytes]:
    """按精确原始字节名称查找唯一条目并返回 (entry, archive, raw_bytes)。"""
    matches = [e for e in parsed["entries"] if e.raw_name == raw_name]
    if len(matches) != 1:
        raise KeyError(f"条目匹配数异常 ({len(matches)}): {raw_name!r}")
    entry = matches[0]
    return entry, parsed["archives"][entry.key], parsed["unpacked_map"][entry.key]
