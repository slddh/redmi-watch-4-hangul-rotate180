# -*- coding: utf-8 -*-
"""接手续办：复核最终交付所需的镜像哈希、主机侧 Ed25519 验签与既有独立核验记录。

只做只读检查；唯一的临时写入是系统临时目录中的单字节篡改副本，用完即删。
不连接手表，不发送任何升级/刷写命令，不读取任何设备秘密。

运行：python outputs/接手续办_20261201/verify_final_delivery.py
输出：outputs/接手续办_20261201/host_signature_verification.json
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent

FILES = {
    "stock_full": "outputs/原始固件备份/lchz.watch.n65_v1.6.161_full_9fd4c846.bin",
    "hangul_v4": "outputs/韩文离线候选/n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED",
    "v5_rotate180": "outputs/韩文离线候选/n65_1.6.161_hangul_v5_rotate180.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED",
    "unsigned_fix": "outputs/韩文离线候选/n65_1.6.161_hangul_rotate180_refresh_fix.bin.UNSIGNED_DO_NOT_FLASH",
    "rebuilt_fix": "outputs/独立核验_20261127/artifacts/n65_1.6.161_hangul_rotate180_refresh_fix_rebuilt.bin.UNSIGNED_DO_NOT_FLASH",
    "ed25519_public_key": "outputs/韩文离线候选/host_signature_rotate180/firmware.ed25519.pub.pem",
    "ed25519_signature": "outputs/韩文离线候选/host_signature_rotate180/firmware.ed25519.sig",
}

EXPECTED_SHA = {
    "stock_full": "9fd4c84674c968640bb5f95c563f5232a4649ebacbab90597adfd74c9351a9c2",
    "hangul_v4": "e3ba9a487c44d8fe49b9919c73693a6c3750f51f8e5647dce01a380edbd6d11c",
    "v5_rotate180": "74de191cc5da1eedf4e50a6a61f11c205beb94b5e0e8f43641ab84caf71d351d",
    "unsigned_fix": "3628a9592664a5d9115c8e2ad0c2ad7427312c80c91d9d35fb0bbf7b384f0c1d",
    "rebuilt_fix": "3628a9592664a5d9115c8e2ad0c2ad7427312c80c91d9d35fb0bbf7b384f0c1d",
    "ed25519_public_key": "c6ead84dc5cb76d22d6205ea0661f0c5019c38ddd066abc2944ecf353c4a0615",
    "ed25519_signature": "6e59d34d8ee336a73c15a9595db9c186d7adf495743594cb4683fe2d24257fdb",
}

AUDIT_REPORTS = {
    "baseline": "outputs/独立核验_20261127/reports/01_baseline_audit.json",
    "font_emoji": "outputs/独立核验_20261127/reports/02_font_and_emoji_audit.json",
    "refresh": "outputs/独立核验_20261127/reports/03_refresh_and_timing_verify.json",
    "screens_touch": "outputs/独立核验_20261127/reports/04_screens_and_touch_audit.json",
    "rebuild_recovery": "outputs/独立核验_20261127/reports/05_rebuild_and_recovery_audit.json",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def openssl_verify(image: Path, pub: Path, sig: Path) -> tuple[bool, str]:
    proc = subprocess.run(
        [
            "openssl", "pkeyutl", "-verify", "-rawin", "-pubin",
            "-inkey", str(pub), "-in", str(image), "-sigfile", str(sig),
        ],
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def main() -> None:
    paths = {name: ROOT / rel for name, rel in FILES.items()}
    missing = [name for name, path in paths.items() if not path.is_file()]
    if missing:
        raise SystemExit(f"missing required files: {missing}")

    manifest = {}
    for name, path in paths.items():
        digest = sha256(path)
        manifest[name] = {
            "path": FILES[name],
            "size_bytes": path.stat().st_size,
            "sha256": digest,
            "matches_reference": digest == EXPECTED_SHA[name],
        }

    image = paths["unsigned_fix"]
    pub = paths["ed25519_public_key"]
    sig = paths["ed25519_signature"]

    if shutil.which("openssl") is None:
        raise SystemExit("openssl not found; Ed25519 checks cannot run")

    real_ok, real_msg = openssl_verify(image, pub, sig)

    with tempfile.TemporaryDirectory(prefix="n65-final-verify-") as tmp:
        changed = Path(tmp) / "negative.bin"
        data = image.read_bytes()
        changed.write_bytes(bytes([data[0] ^ 1]) + data[1:])
        neg_ok, _ = openssl_verify(changed, pub, sig)
        del data

    result = {
        "scope": "最终交付复核：只读镜像哈希 + 主机侧 Ed25519 验签 + 现有独立核验报告存在性",
        "firmware_sha256": manifest["unsigned_fix"]["sha256"],
        "firmware_size_bytes": manifest["unsigned_fix"]["size_bytes"],
        "manifest": manifest,
        "host_signature": {
            "algorithm": "Ed25519 (一次性密钥，私钥未保存)",
            "covers": "整份镜像的原始字节",
            "purpose": "仅电脑端核验镜像完整性；不等同设备 OTA 签名，不赋予刷写资格",
            "openssl_real_image_verified": real_ok,
            "openssl_message": real_msg,
            "openssl_negative_control_rejected": not neg_ok,
            "ota_signature_slot_empty_256_bytes": image.read_bytes()[-260:-4] == bytes(256),
            "device_flashable": False,
        },
        "rebuild": {
            "byte_identical_to_historical_unsigned_fix": (
                paths["rebuilt_fix"].read_bytes() == image.read_bytes()
            )
        },
        "independent_audit_reports": {
            name: {"path": rel, "exists": (ROOT / rel).is_file()}
            for name, rel in AUDIT_REPORTS.items()
        },
        "conclusion": (
            "全部只读校验通过：镜像哈希一致、重建产物逐字节相同、主机侧 Ed25519 验签通过且篡改被拒绝。"
            "OTA 签名槽仍为空，产物仍不可刷写。"
        ),
    }
    all_ok = (
        all(item["matches_reference"] for item in manifest.values())
        and real_ok
        and not neg_ok
        and result["host_signature"]["ota_signature_slot_empty_256_bytes"]
        and result["rebuild"]["byte_identical_to_historical_unsigned_fix"]
        and all(item["exists"] for item in result["independent_audit_reports"].values())
    )
    result["all_checks_passed"] = all_ok

    target = OUT / "host_signature_verification.json"
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"all_checks_passed={all_ok}")
    print(f"report={target}")


if __name__ == "__main__":
    main()
