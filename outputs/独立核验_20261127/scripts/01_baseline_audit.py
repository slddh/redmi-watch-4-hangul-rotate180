# -*- coding: utf-8 -*-
"""步骤 1：只读基线建立、容器解析、原厂 RSA 验签与四包逐条对比。"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_audit import (  # noqa: E402
    BL_PATH,
    FACTORY_PATH,
    NFC_PATH,
    PACKAGES,
    REPORTS_DIR,
    RSA_MODULUS_UPDATER_OFFSET,
    WORKSPACE_ROOT,
    ensure_dirs,
    parse_container_from_bytes,
    sha256_bytes,
    write_json,
)


def extract_rsa_public_key_from_updater(updater_bytes: bytes) -> tuple[rsa.RSAPublicKey, str, str]:
    """从 updater 偏移 124176 提取 512 字节 ASCII 十六进制 RSA-2048 公钥模数。"""
    hex_slice = updater_bytes[RSA_MODULUS_UPDATER_OFFSET : RSA_MODULUS_UPDATER_OFFSET + 512]
    modulus_hex = hex_slice.decode("ascii")
    if len(modulus_hex) != 512 or any(c not in "0123456789abcdefABCDEF" for c in modulus_hex):
        raise ValueError("提取的 RSA 公钥模数非 512 位十六进制 ASCII")
    modulus_int = int(modulus_hex, 16)
    public_numbers = rsa.RSAPublicNumbers(e=65537, n=modulus_int)
    public_key = public_numbers.public_key()
    pem_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return public_key, sha256_bytes(pem_bytes), modulus_hex.lower()


def verify_rsa_pkcs1_v15_sha256(public_key: rsa.RSAPublicKey, payload: bytes, signature: bytes) -> bool:
    """校验 RSASSA-PKCS1-v1_5 + SHA-256 签名。"""
    try:
        public_key.verify(signature, payload, padding.PKCS1v15(), hashes.SHA256())
        return True
    except InvalidSignature:
        return False


def diff_packages(label_a: str, parsed_a: dict, label_b: str, parsed_b: dict) -> dict:
    """以原始条目录位置/原始字节名称为键，逐条比较两个包的组件差异。"""
    entries_a = parsed_a["entries"]
    entries_b = parsed_b["entries"]
    same_directory_layout = [e.key for e in entries_a] == [e.key for e in entries_b]
    if not same_directory_layout:
        raise ValueError(f"{label_a} 与 {label_b} 目录结构不一致")

    changed_entries = []
    unchanged_archive_count = 0
    for entry in entries_a:
        key = entry.key
        arc_a = parsed_a["archives"][key]
        arc_b = parsed_b["archives"][key]
        raw_a = parsed_a["unpacked_map"][key]
        raw_b = parsed_b["unpacked_map"][key]
        if arc_a == arc_b and raw_a == raw_b:
            unchanged_archive_count += 1
            continue
        changed_entries.append(
            {
                "index": entry.index,
                "entry_offset": entry.entry_offset,
                "raw_name_hex": entry.raw_name.hex(),
                "display_name": entry.gbk_display,
                "archive_changed": arc_a != arc_b,
                "raw_changed": raw_a != raw_b,
                f"{label_a}_archive_size": len(arc_a),
                f"{label_b}_archive_size": len(arc_b),
                f"{label_a}_raw_size": len(raw_a),
                f"{label_b}_raw_size": len(raw_b),
                f"{label_a}_raw_sha256": sha256_bytes(raw_a),
                f"{label_b}_raw_sha256": sha256_bytes(raw_b),
            }
        )

    updater_a = parsed_a["updater_bytes"]
    updater_b = parsed_b["updater_bytes"]
    updater_diff_offsets = [
        i for i, (ba, bb) in enumerate(zip(updater_a, updater_b)) if ba != bb
    ]

    return {
        "pair": f"{label_a} -> {label_b}",
        "same_directory_layout": same_directory_layout,
        "unchanged_compressed_entries": unchanged_archive_count,
        "changed_entries_count": len(changed_entries),
        "changed_entries": changed_entries,
        "updater_byte_identical": updater_a == updater_b,
        "updater_diff_byte_count": len(updater_diff_offsets),
        "updater_diff_span": (
            [min(updater_diff_offsets), max(updater_diff_offsets)] if updater_diff_offsets else None
        ),
    }


def main() -> None:
    ensure_dirs()
    expected_user_hashes = {
        "stock": "9fd4c84674c968640bb5f95c563f5232a4649ebacbab90597adfd74c9351a9c2",
        "v4": "e3ba9a487c44d8fe49b9919c73693a6c3750f51f8e5647dce01a380edbd6d11c",
        "fix": "3628a9592664a5d9115c8e2ad0c2ad7427312c80c91d9d35fb0bbf7b384f0c1d",
    }

    raw_files: dict[str, bytes] = {}
    parsed_files: dict[str, dict] = {}
    package_summaries: dict[str, dict] = {}

    for label, path in PACKAGES.items():
        if not path.exists():
            raise FileNotFoundError(f"缺少待核验文件: {path}")
        data = path.read_bytes()
        raw_files[label] = data
        parsed = parse_container_from_bytes(data)
        parsed_files[label] = parsed

        if label in expected_user_hashes:
            assert parsed["sha256"] == expected_user_hashes[label], (
                label,
                parsed["sha256"],
                expected_user_hashes[label],
            )

    # 统计因 UTF-8(replace) 导致重名的问题，证明必须使用位置/原始名称字节作为键
    stock_parsed = parsed_files["stock"]
    utf8_names = [e.utf8_replace for e in stock_parsed["entries"]]
    raw_names = [e.raw_name for e in stock_parsed["entries"]]
    utf8_counts = Counter(utf8_names)
    colliding_utf8 = {
        name: [e.index for e in stock_parsed["entries"] if e.utf8_replace == name]
        for name, cnt in utf8_counts.items()
        if cnt > 1
    }

    # 提取原厂公钥与本地对照公钥，执行双重 RSA-2048 验签
    stock_pub, stock_pub_fp, _ = extract_rsa_public_key_from_updater(stock_parsed["updater_bytes"])
    v4_pub, v4_pub_fp, _ = extract_rsa_public_key_from_updater(parsed_files["v4"]["updater_bytes"])

    # 单比特翻转负对照测试（确保原厂签名验证非空操作）
    stock_raw = raw_files["stock"]
    signed_end = stock_parsed["signed_range_end_exclusive"]
    tampered_payload = bytearray(stock_raw[:signed_end])
    tampered_payload[1000] ^= 0x01
    negative_control_rejected = not verify_rsa_pkcs1_v15_sha256(
        stock_pub, bytes(tampered_payload), stock_parsed["signature_bytes"]
    )
    assert negative_control_rejected

    for label, path in PACKAGES.items():
        parsed = parsed_files[label]
        data = raw_files[label]
        payload = data[: parsed["signed_range_end_exclusive"]]
        sig = parsed["signature_bytes"]
        pkg_pub, pkg_pub_fp, _ = extract_rsa_public_key_from_updater(parsed["updater_bytes"])

        package_summaries[label] = {
            "path": str(path),
            "size_bytes": parsed["file_size"],
            "sha256": parsed["sha256"],
            "outer_magic_hex": parsed["outer_magic_hex"],
            "version_ascii": parsed["version_ascii"],
            "entry_count": parsed["entry_count"],
            "all_in_bounds": parsed["all_in_bounds"],
            "all_zip_crc_ok": parsed["all_zip_crc_ok"],
            "all_ext_crc_ok": parsed["all_ext_crc_ok"],
            "updater_crc_ok": parsed["updater_crc_ok"],
            "directory_crc_ok": parsed["directory_crc_ok"],
            "inner_container_crc_ok": parsed["inner_container_crc_ok"],
            "totals_match": parsed["totals_match"],
            "header_totals_bytes": parsed["header_totals"],
            "free_space_field_bytes": parsed["free_space_field_bytes"],
            "free_space_matches_formula": parsed["free_space_matches_fw_plus_largest_sys_zip"],
            "inner_size_matches_cursor": parsed["inner_size_matches_cursor"],
            "updater_sha256": parsed["updater_sha256"],
            "embedded_rsa_pubkey_sha256": pkg_pub_fp,
            "matches_stock_rsa_pubkey": pkg_pub_fp == stock_pub_fp,
            "signed_payload_sha256": sha256_bytes(payload),
            "signature_is_all_zero": parsed["signature_is_all_zero"],
            "trailer_hex": parsed["trailer_hex"],
            "stock_rsa_signature_valid": verify_rsa_pkcs1_v15_sha256(stock_pub, payload, sig),
            "embedded_rsa_signature_valid": verify_rsa_pkcs1_v15_sha256(pkg_pub, payload, sig),
        }

    # 关键国行与基础硬件组件哈希对比
    preserved_targets = {
        "nfc_sn100": NFC_PATH,
        "bootloader_vela_bl": BL_PATH,
        "factory_vela_factory": FACTORY_PATH,
    }
    preserved_hashes = {}
    for tag, raw_target in preserved_targets.items():
        hashes_by_pkg = {}
        for label, parsed in parsed_files.items():
            entry = next(e for e in parsed["entries"] if e.raw_name == raw_target)
            hashes_by_pkg[label] = sha256_bytes(parsed["unpacked_map"][entry.key])
        preserved_hashes[tag] = {
            "path": raw_target.decode("ascii"),
            "all_four_identical": len(set(hashes_by_pkg.values())) == 1,
            "raw_sha256": hashes_by_pkg,
        }

    provenance_path = WORKSPACE_ROOT / "outputs" / "source_provenance.json"
    provenance = json.loads(provenance_path.read_text(encoding="utf-8")) if provenance_path.exists() else None

    report = {
        "scope": "只读基线与四包容器/签名/组件逐条独立对比（未连接手表）",
        "stock_provenance_record": provenance,
        "provenance_note": "本地原厂文件与公开存档发布页元数据（大小/SHA-256）及包内内置原厂 RSA-2048 公钥自洽，但无小米在线官方签名公钥独立外部对照。",
        "rsa_negative_control_single_bit_flip_rejected": negative_control_rejected,
        "stock_rsa_pubkey_sha256": stock_pub_fp,
        "v4_v5_local_rsa_pubkey_sha256": v4_pub_fp,
        "container_name_collision_audit": {
            "entry_count": len(raw_names),
            "unique_raw_name_bytes": len(set(raw_names)),
            "unique_utf8_replace_names": len(set(utf8_names)),
            "utf8_replace_collision_groups": len(colliding_utf8),
            "colliding_entry_indices_sample": colliding_utf8,
            "conclusion": "非 UTF-8 音频文件名用 UTF-8(replace) 解码会产生重名组，必须按容器索引/偏移/原始字节识别。",
        },
        "packages": package_summaries,
        "comparisons": {
            "stock_vs_v4": diff_packages("stock", parsed_files["stock"], "v4", parsed_files["v4"]),
            "stock_vs_v5": diff_packages("stock", parsed_files["stock"], "v5", parsed_files["v5"]),
            "stock_vs_fix": diff_packages("stock", parsed_files["stock"], "fix", parsed_files["fix"]),
            "v4_vs_v5": diff_packages("v4", parsed_files["v4"], "v5", parsed_files["v5"]),
            "v4_vs_fix": diff_packages("v4", parsed_files["v4"], "fix", parsed_files["fix"]),
        },
        "critical_cn_and_boot_components": preserved_hashes,
    }

    write_json(REPORTS_DIR / "01_baseline_audit.json", report)
    print(json.dumps({
        "status": "OK",
        "packages": {
            k: {
                "size": v["size_bytes"],
                "sha256": v["sha256"],
                "stock_rsa_valid": v["stock_rsa_signature_valid"],
                "embedded_rsa_valid": v["embedded_rsa_signature_valid"],
                "sig_zero": v["signature_is_all_zero"],
                "crc_ok": v["all_zip_crc_ok"] and v["all_ext_crc_ok"] and v["directory_crc_ok"] and v["inner_container_crc_ok"] and v["updater_crc_ok"],
            }
            for k, v in package_summaries.items()
        },
        "changed_vs_stock": {
            k: [c["display_name"] for c in v["changed_entries"]]
            for k, v in report["comparisons"].items()
        },
        "utf8_collisions": len(colliding_utf8),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
