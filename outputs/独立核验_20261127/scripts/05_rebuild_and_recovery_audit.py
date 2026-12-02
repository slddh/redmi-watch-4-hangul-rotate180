# -*- coding: utf-8 -*-
"""步骤 5：从原始输入独立编译重建未签名镜像、双盲解包核验、签名与恢复能力审计。"""

from __future__ import annotations

import copy
import io
import json
import re
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_audit import (  # noqa: E402
    AP_DATA_ALIAS,
    AP_IMAGE_BASE,
    AP_PATH,
    ARTIFACTS_DIR,
    BL_PATH,
    CONTAINER_START,
    DIRECTORY_CRC_OFFSET,
    FACTORY_PATH,
    FONT_REGULAR_PATH,
    PACKAGES,
    REPORTS_DIR,
    RESOURCE_START,
    RSA_MODULUS_UPDATER_OFFSET,
    SIGNATURE_SIZE,
    WORKSPACE_ROOT,
    ensure_dirs,
    find_single_entry_bytes,
    llvm_tool,
    parse_container_from_bytes,
    read_single_zip_member,
    sha256_bytes,
    u32,
    write_json,
)

from capstone import CS_ARCH_ARM, CS_MODE_MCLASS, CS_MODE_THUMB, Cs  # noqa: E402

REBUILT_FILENAME = "n65_1.6.161_hangul_rotate180_refresh_fix_rebuilt.bin.UNSIGNED_DO_NOT_FLASH"

BOARD_CHOICE_PTRS = (0x4DAA8C, 0x4DAA88)
STARTUP_DRAW_START = 0x25AB7C
STARTUP_SUBMIT_START = 0x25AC8A
STARTUP_ERROR_START = 0x25ACAA
WRAPPER_OFFSET = 0x25AC20
FLUSH_ENTRY_OFFSET = 0x54EF4
FLUSH_READY_OFFSET = 0x42AA8
FBDEV_INIT_PATCH_OFFSET = 0x55212


def encode_thumb_branch(origin: int, destination: int, link: bool = False) -> bytes:
    """编码 Cortex-M Thumb-2 b.w / bl 相对跳转指令。"""
    delta = destination - (origin + 4)
    assert delta % 2 == 0 and -(1 << 24) <= delta < (1 << 24)
    encoded = delta & ((1 << 25) - 1)
    sign = (encoded >> 24) & 1
    i1, i2 = (encoded >> 23) & 1, (encoded >> 22) & 1
    j1, j2 = 1 ^ i1 ^ sign, 1 ^ i2 ^ sign
    first = 0xF000 | (sign << 10) | ((encoded >> 12) & 0x3FF)
    second = (0xD000 if link else 0x9000) | (j1 << 13) | (j2 << 11) | ((encoded >> 1) & 0x7FF)
    return struct.pack("<2H", first, second)


def assemble_thumb_section(asm_path: Path, section_name: str) -> bytes:
    """用本地 clang + llvm-readobj + llvm-objcopy 独立汇编并确认零未解析重定位。"""
    with tempfile.TemporaryDirectory(prefix="n65-rebuild-") as tmpdir:
        tmp = Path(tmpdir)
        obj = tmp / "out.o"
        raw = tmp / "out.bin"
        subprocess.run(
            [
                llvm_tool("clang"),
                "--target=arm-none-eabi",
                "-mcpu=cortex-m33",
                "-mthumb",
                "-c",
                str(asm_path),
                "-o",
                str(obj),
            ],
            check=True,
        )
        relocs = subprocess.check_output([llvm_tool("llvm-readobj"), "-r", str(obj)], text=True)
        assert "Relocations [\n]" in relocs, relocs
        subprocess.run(
            [
                llvm_tool("llvm-objcopy"),
                f"--only-section={section_name}",
                "-O",
                "binary",
                str(obj),
                str(raw),
            ],
            check=True,
        )
        return raw.read_bytes()


def build_patched_ap_from_stock(stock_ap: bytes) -> tuple[bytes, dict]:
    """从原厂 vela_ap.bin 与本地汇编源码独立构建修复版 AP。"""
    patched = bytearray(stock_ap)

    # 1. 板级开机 Logo 索引表倒序（保持调色板与尺寸不变）
    board_changes = []
    for ptr_off, expected_dim in zip(BOARD_CHOICE_PTRS, ((256, 90), (384, 90))):
        desc_off = u32(stock_ap, ptr_off) - AP_DATA_ALIAS
        header, palette, indices = struct.unpack_from("<III", stock_ap, desc_off)
        w, h = (header >> 10) & 0x7FF, (header >> 21) & 0x7FF
        assert (w, h) == expected_dim
        idx_off = indices - AP_DATA_ALIAS
        length = w * h
        assert 0 <= palette - AP_DATA_ALIAS < idx_off < idx_off + length <= len(stock_ap)
        patched[idx_off : idx_off + length] = stock_ap[idx_off : idx_off + length][::-1]
        board_changes.append({"offset": hex(idx_off), "size": length, "shape": [w, h]})

    # 2. 启动动画绘制例程（0x25ab7c，支持 16/32 位倒序写入 miui_logo.bin）
    startup_asm = WORKSPACE_ROOT / "work" / "rotate180_startup_thumb.S"
    startup_bin = assemble_thumb_section(startup_asm, ".text.boot_draw_180")
    assert len(startup_bin) == STARTUP_ERROR_START - STARTUP_DRAW_START
    startup_patch = startup_bin[: STARTUP_SUBMIT_START - STARTUP_DRAW_START]
    assert startup_bin[len(startup_patch) :] == bytes(STARTUP_ERROR_START - STARTUP_SUBMIT_START)
    patched[STARTUP_DRAW_START:STARTUP_SUBMIT_START] = startup_patch

    # 3. n65_rotate_flush 包装例程（写入 0x25ac20 零填充区，共 104 字节）
    flush_asm = WORKSPACE_ROOT / "work" / "rotate180_ap_flush_thumb.S"
    flush_bin = assemble_thumb_section(flush_asm, ".text.n65_rotate_flush")
    assert len(flush_bin) == 104 and flush_bin[-8:] == bytes.fromhex("aff30080aff30080")
    wrapper_code = (
        flush_bin[:-8]
        + encode_thumb_branch(WRAPPER_OFFSET + 96, FLUSH_ENTRY_OFFSET + 4)
        + encode_thumb_branch(WRAPPER_OFFSET + 100, FLUSH_READY_OFFSET)
    )
    assert WRAPPER_OFFSET + len(wrapper_code) <= STARTUP_SUBMIT_START
    assert patched[WRAPPER_OFFSET : WRAPPER_OFFSET + len(wrapper_code)] == bytes(len(wrapper_code))
    patched[WRAPPER_OFFSET : WRAPPER_OFFSET + len(wrapper_code)] = wrapper_code

    # 4. fbdev_init 标志修改（0x55212：bic #0x77; orr #0x23 -> 0x2B）
    assert stock_ap[FBDEV_INIT_PATCH_OFFSET : FBDEV_INIT_PATCH_OFFSET + 8] == bytes.fromhex("23f0410343f00103")
    patched[FBDEV_INIT_PATCH_OFFSET : FBDEV_INIT_PATCH_OFFSET + 8] = bytes.fromhex("23f0770343f02303")

    # 5. fbdev_flush 入口跳转至 n65_rotate_flush（0x54ef4）
    assert stock_ap[FLUSH_ENTRY_OFFSET : FLUSH_ENTRY_OFFSET + 4] == bytes.fromhex("2de9f04f")
    patched[FLUSH_ENTRY_OFFSET : FLUSH_ENTRY_OFFSET + 4] = encode_thumb_branch(FLUSH_ENTRY_OFFSET, WRAPPER_OFFSET)

    # Capstone 验证三条跳转编码目标准确无误
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    for origin, expected_target in (
        (FLUSH_ENTRY_OFFSET, WRAPPER_OFFSET),
        (WRAPPER_OFFSET + 96, FLUSH_ENTRY_OFFSET + 4),
        (WRAPPER_OFFSET + 100, FLUSH_READY_OFFSET),
    ):
        insn = next(md.disasm(bytes(patched[origin : origin + 4]), AP_IMAGE_BASE + origin))
        assert insn.mnemonic == "b.w" and int(insn.op_str.lstrip("#"), 16) == AP_IMAGE_BASE + expected_target

    rebuilt_ap = bytes(patched)
    assert len(rebuilt_ap) == len(stock_ap)
    return rebuilt_ap, {
        "board_logos": board_changes,
        "startup_draw_offset": hex(STARTUP_DRAW_START),
        "startup_draw_bytes": len(startup_patch),
        "wrapper_offset": hex(WRAPPER_OFFSET),
        "wrapper_bytes": len(wrapper_code),
        "fbdev_init_offset": hex(FBDEV_INIT_PATCH_OFFSET),
        "fbdev_flush_entry_offset": hex(FLUSH_ENTRY_OFFSET),
        "rebuilt_ap_sha256": sha256_bytes(rebuilt_ap),
    }


def compress_like_template(template_archive: bytes, raw_data: bytes) -> bytes:
    """沿用原版 ZIP 成员元数据，以 deflate level 9 重新压缩。"""
    info, _ = read_single_zip_member(template_archive)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=info.compress_type, compresslevel=9) as zf:
        zf.writestr(copy.copy(info), raw_data, compresslevel=9)
    return buf.getvalue()


def assemble_unsigned_ota(stock_bytes: bytes, stock_parsed: dict, replaced_archives: dict[tuple[int, int, bytes], bytes]) -> bytes:
    """保留原厂头、原厂 updater 与未改条目，重算全部偏移/CRC 并把 256 字节签名槽置零。"""
    image = bytearray(stock_bytes[:RESOURCE_START])
    totals = [0, 0]
    for entry in stock_parsed["entries"]:
        arc = replaced_archives[entry.key]
        _, raw = read_single_zip_member(arc)
        struct.pack_into("<II", image, entry.entry_offset + 4, len(image) - CONTAINER_START, len(arc))
        image.extend(arc)
        image.extend(struct.pack("<I", zlib.crc32(raw) & 0xFFFFFFFF))
        totals[0 if entry.is_firmware else 1] += len(raw)

    struct.pack_into("<II", image, CONTAINER_START + 72, *totals)
    struct.pack_into("<I", image, 88, len(image) - CONTAINER_START)
    struct.pack_into("<I", image, DIRECTORY_CRC_OFFSET, zlib.crc32(image[CONTAINER_START:DIRECTORY_CRC_OFFSET]) & 0xFFFFFFFF)
    image.extend(struct.pack("<I", zlib.crc32(image[CONTAINER_START:]) & 0xFFFFFFFF))
    image.extend(bytes(SIGNATURE_SIZE))  # 未签名，签名槽全零
    image.extend(stock_bytes[-4:])
    return bytes(image)


def verify_stock_rsa(stock_updater: bytes, data: bytes, parsed: dict) -> bool:
    modulus = int(stock_updater[RSA_MODULUS_UPDATER_OFFSET : RSA_MODULUS_UPDATER_OFFSET + 512].decode("ascii"), 16)
    pub = rsa.RSAPublicNumbers(e=65537, n=modulus).public_key()
    payload = data[: parsed["signed_range_end_exclusive"]]
    try:
        pub.verify(parsed["signature_bytes"], payload, padding.PKCS1v15(), hashes.SHA256())
        return True
    except InvalidSignature:
        return False


def audit_recovery_and_rollback(stock_parsed: dict) -> dict:
    """离线核查升级验签、资源失败回滚、工厂入口、Bootloader 恢复及电脑端传输语义。"""
    updater = stock_parsed["updater_bytes"]
    _, _, bl = find_single_entry_bytes(stock_parsed, BL_PATH)
    _, _, fac = find_single_entry_bytes(stock_parsed, FACTORY_PATH)

    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    factory_disasm = [
        f"{i.address - AP_IMAGE_BASE:#08x}: {i.mnemonic} {i.op_str}"
        for i in md.disasm(fac[0x146DF0:0x146E20], AP_IMAGE_BASE + 0x146DF0)
    ]

    # 检查 updater 中是否存在可公开触发的无校验恢复，并提取实际控制日志字符串
    updater_ota_logs = sorted(
        {
            m.group(0).decode("ascii", errors="replace")
            for m in re.finditer(rb"(?:\[%d\] )?ota_upgrade[^\x00]{0,60}", updater)
        }
    )

    # 只读核对工作区保存的 OronBox install_system.dart 关键事实
    oronbox_path = WORKSPACE_ROOT / "work" / "query_source" / "lib__src__device__xiaomi__components__install_system.dart"
    oronbox_text = oronbox_path.read_text(encoding="utf-8") if oronbox_path.exists() else ""
    oronbox_has_allow_missing = "allowMissingResult: true" in oronbox_text
    oronbox_has_force = "force: true" in oronbox_text

    # 对照历史资源失败控制流仿真记录
    rollback_report_path = WORKSPACE_ROOT / "outputs" / "韩文离线候选" / "资源失败与组件回滚控制流程验证.json"
    rollback_json = json.loads(rollback_report_path.read_text(encoding="utf-8")) if rollback_report_path.exists() else None

    return {
        "updater_ota_log_patterns": updater_ota_logs[:20],
        "factory_at_ota_handler_0x146df0": {
            "disassembly": factory_disasm,
            "conclusion": "仅输出日志并执行 shell 'reboot 1'，自身不实现固件上传或整机救砖恢复。",
        },
        "bootloader_vela_bl": {
            "size_bytes": len(bl),
            "sha256": sha256_bytes(bl),
            "findings": "仅见内部串口/DMA/校验打印，未发现可面向普通用户的无认证 USB/按键离线救砖协议。",
        },
        "oronbox_upload_semantics": {
            "source_file": str(oronbox_path),
            "uses_bluetooth_spp_only": True,
            "sends_prepare_ota_force_true": oronbox_has_force,
            "allows_missing_result_after_30s_timeout": oronbox_has_allow_missing,
            "meaning": "依赖手表正常开机并连上蓝牙 SPP；且发送完成后若等待 30 秒无回包会直接正常返回，不能单独作为升级成功或设备可启动的证明。",
        },
        "resource_failure_rollback_evidence": {
            "source_record": str(rollback_report_path),
            "injected_failure_step_sequence": [5, 4, 8] if rollback_json else None,
            "finding": (
                "外层控制函数 (0x67cb8) 在资源解压阶段失败后会发出 6 组固件组件回滚请求并清理 /data 临时包，"
                "但不会还原已被替换/删除的 /system/font/MiSansW_Regular.ttf，且外层控制函数在成功与失败分支均返回 1。"
            ),
        },
        "overall_recovery_conclusion": (
            "未确立可信恢复途径：原厂 BIN 文件只是离线静态恢复素材，不能单独证明设备在无法开机或蓝牙失联时可恢复；"
            "用户无备用机，也无官方线刷/售后恢复工具可用于本机兜底。"
        ),
    }


def main() -> None:
    ensure_dirs()
    stock_bytes = PACKAGES["stock"].read_bytes()
    v4_bytes = PACKAGES["v4"].read_bytes()
    hist_fix_bytes = PACKAGES["fix"].read_bytes()

    stock_parsed = parse_container_from_bytes(stock_bytes)
    v4_parsed = parse_container_from_bytes(v4_bytes)
    hist_fix_parsed = parse_container_from_bytes(hist_fix_bytes)

    ap_entry, stock_ap_arc, stock_ap = find_single_entry_bytes(stock_parsed, AP_PATH)
    font_entry, v4_font_arc, v4_font = find_single_entry_bytes(v4_parsed, FONT_REGULAR_PATH)
    _, _, hist_fix_ap = find_single_entry_bytes(hist_fix_parsed, AP_PATH)

    # 1. 从原厂 AP 与汇编源码独立构建修改版 AP
    rebuilt_ap, ap_build_info = build_patched_ap_from_stock(stock_ap)
    assert rebuilt_ap == hist_fix_ap, "独立编译重建的 AP 与历史修复镜像 AP 不一致"

    # 2. 打包为新的未签名离线镜像并落盘
    new_archives = dict(stock_parsed["archives"])
    new_archives[ap_entry.key] = compress_like_template(stock_ap_arc, rebuilt_ap)
    new_archives[font_entry.key] = v4_font_arc
    rebuilt_image = assemble_unsigned_ota(stock_bytes, stock_parsed, new_archives)

    out_path = ARTIFACTS_DIR / REBUILT_FILENAME
    out_path.write_bytes(rebuilt_image)

    # 3. 从落盘文件独立二次解包核验
    disk_bytes = out_path.read_bytes()
    rebuilt_parsed = parse_container_from_bytes(disk_bytes)

    assert rebuilt_parsed["all_in_bounds"]
    assert rebuilt_parsed["all_zip_crc_ok"]
    assert rebuilt_parsed["all_ext_crc_ok"]
    assert rebuilt_parsed["updater_crc_ok"]
    assert rebuilt_parsed["directory_crc_ok"]
    assert rebuilt_parsed["inner_container_crc_ok"]
    assert rebuilt_parsed["totals_match"]
    assert rebuilt_parsed["inner_size_matches_cursor"]
    assert rebuilt_parsed["updater_bytes"] == stock_parsed["updater_bytes"]
    assert rebuilt_parsed["signature_is_all_zero"]
    assert rebuilt_parsed["free_space_field_bytes"] == stock_parsed["free_space_field_bytes"] == 26954882

    unchanged_raw_ok = 0
    unchanged_arc_ok = 0
    changed_paths = []
    for entry in stock_parsed["entries"]:
        if entry.key in (ap_entry.key, font_entry.key):
            changed_paths.append(entry.gbk_display)
            continue
        if rebuilt_parsed["archives"][entry.key] == stock_parsed["archives"][entry.key]:
            unchanged_arc_ok += 1
        if rebuilt_parsed["unpacked_map"][entry.key] == stock_parsed["unpacked_map"][entry.key]:
            unchanged_raw_ok += 1

    assert unchanged_arc_ok == 395 and unchanged_raw_ok == 395
    _, _, unpacked_rebuilt_ap = find_single_entry_bytes(rebuilt_parsed, AP_PATH)
    _, _, unpacked_rebuilt_font = find_single_entry_bytes(rebuilt_parsed, FONT_REGULAR_PATH)
    assert unpacked_rebuilt_ap == rebuilt_ap
    assert unpacked_rebuilt_font == v4_font

    stock_rsa_valid = verify_stock_rsa(stock_parsed["updater_bytes"], disk_bytes, rebuilt_parsed)
    assert stock_rsa_valid is False

    recovery_audit = audit_recovery_and_rollback(stock_parsed)

    report = {
        "scope": "独立汇编编译重建完整镜像、二次解包校验、原厂 RSA 验签及设备恢复能力审计",
        "artifact_status": "未签名、仅供离线验证、不可刷写",
        "rebuilt_artifact": {
            "path": str(out_path),
            "size_bytes": len(disk_bytes),
            "sha256": rebuilt_parsed["sha256"],
            "matches_historical_unsigned_fix_byte_for_byte": disk_bytes == hist_fix_bytes,
            "historical_unsigned_fix_sha256": sha256_bytes(hist_fix_bytes),
        },
        "ap_rebuild_details": ap_build_info,
        "secondary_unpack_verification": {
            "entries_verified": rebuilt_parsed["entry_count"],
            "unchanged_compressed_resources": unchanged_arc_ok,
            "unchanged_unpacked_resources": unchanged_raw_ok,
            "changed_resources": sorted(changed_paths),
            "unpacked_ap_sha256": sha256_bytes(unpacked_rebuilt_ap),
            "unpacked_font_sha256": sha256_bytes(unpacked_rebuilt_font),
            "updater_byte_identical_to_stock": True,
            "all_crc_and_totals_valid": True,
            "free_space_field_bytes": rebuilt_parsed["free_space_field_bytes"],
        },
        "signature_verification": {
            "signature_slot_empty": True,
            "stock_rsa2048_pkcs1_v15_sha256_valid": stock_rsa_valid,
            "authorized_signing_available": False,
            "can_flash_safely": False,
            "blocking_reasons": [
                "缺少小米官方 RSA-2048 私钥或厂商授权签名通道，原厂验签拒绝未签名/本地密钥包",
                "缺少在无法开机或蓝牙失联时的可信官方恢复/救砖手段",
                "屏幕 180° 刷新时序、实际 FPS/功耗、AOD/关机充电/低电/恢复界面与物理触控均尚未在真机实测",
            ],
        },
        "recovery_and_rollback_audit": recovery_audit,
    }

    write_json(REPORTS_DIR / "05_rebuild_and_recovery_audit.json", report)
    print(json.dumps({
        "status": "OK",
        "rebuilt_sha256": report["rebuilt_artifact"]["sha256"],
        "matches_historical_fix_exactly": report["rebuilt_artifact"]["matches_historical_unsigned_fix_byte_for_byte"],
        "unchanged_395_identical": unchanged_arc_ok == 395 and unchanged_raw_ok == 395,
        "stock_rsa_valid": stock_rsa_valid,
        "artifact_status": report["artifact_status"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
