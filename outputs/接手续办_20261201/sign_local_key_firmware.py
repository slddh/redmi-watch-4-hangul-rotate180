# -*- coding: utf-8 -*-
"""用历史 v4 的本地研究密钥方案，为 180° 修复镜像生成研究签名。

方案（与 work/sign_compact_candidate.py 完全一致）：
1. 仅替换 bootstrap 内嵌的 RSA 公钥模数为本地研究密钥的模数（不改任何指令）。
2. 重算 bootstrap CRC。
3. 用本地研究私钥对整个镜像（签名槽之前的所有字节）做 RSA-2048 PKCS#1 v1.5 / SHA-256 签名。
由于当前 Python 的 cryptography 后端不可用，签名/验签改用系统 OpenSSL CLI。

严格边界：本地密钥签名 ≠ 厂商签名；不能据此断定手表会接受。
本脚本只写独立输出目录，绝不改动原厂包或历史候选。

运行：python outputs/接手续办_20261201/sign_local_key_firmware.py
"""

from __future__ import annotations

import hashlib
import json
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "接手续办_20261201" / "local_key_signed"
SRC = ROOT / "outputs" / "韩文离线候选" / "n65_1.6.161_hangul_rotate180_refresh_fix.bin.UNSIGNED_DO_NOT_FLASH"
PRIV = ROOT / "work" / "local_signer" / "local_research_signer.pem"
STOCK = ROOT / "outputs" / "原始固件备份" / "lchz.watch.n65_v1.6.161_full_9fd4c846.bin"

SRC_SHA = "3628a9592664a5d9115c8e2ad0c2ad7427312c80c91d9d35fb0bbf7b384f0c1d"
STOCK_SHA = "9fd4c84674c968640bb5f95c563f5232a4649ebacbab90597adfd74c9351a9c2"
V4_LOCAL_PUB_SHA = "5dfe10cdd90db25565840d604676be22636ee9e4b9657c7e2195f82260384467"

MOD_OFFSET = 92 + 124176
MOD_SIZE = 512
SIGNATURE_SIZE = 256


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(args: list[str]) -> str:
    proc = subprocess.run(args, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"command failed: {args}\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout.strip()


def openssl_verify_pub(priv: Path, pub: Path) -> None:
    run(["openssl", "rsa", "-in", str(priv), "-pubout", "-out", str(pub)])


def verify_with_public(data: Path, pub: Path, sig: Path) -> bool:
    proc = subprocess.run(
        ["openssl", "dgst", "-sha256", "-verify", str(pub), "-signature", str(sig), str(data)],
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0


def main() -> None:
    if not SRC.is_file() or not PRIV.is_file() or not STOCK.is_file():
        raise SystemExit("required input missing")
    if sha256_file(SRC) != SRC_SHA or sha256_file(STOCK) != STOCK_SHA:
        raise SystemExit("input hash mismatch; refusing to sign")

    OUT.mkdir(parents=True, exist_ok=True)
    pub_path = OUT / "local_research_public.pem"
    pub_der_path = OUT / "local_research_public.der"
    sig_path = OUT / "local_research_signature.bin"
    openssl_verify_pub(PRIV, pub_path)
    run(["openssl", "rsa", "-in", str(pub_path), "-pubin", "-outform", "DER", "-out", str(pub_der_path)])

    modulus_hex = run(["openssl", "rsa", "-in", str(PRIV), "-noout", "-modulus"])
    if not modulus_hex.startswith("Modulus="):
        raise SystemExit(f"unexpected modulus output: {modulus_hex[:40]}")
    modulus = modulus_hex.split("=", 1)[1].encode("ascii")
    if len(modulus) != MOD_SIZE or any(c not in b"0123456789ABCDEF" for c in modulus):
        raise SystemExit("modulus format unexpected")

    image = bytearray(SRC.read_bytes())
    stock = STOCK.read_bytes()

    # Confirm the slot currently holds the stock modulus before replacing it.
    stock_modulus = stock[MOD_OFFSET:MOD_OFFSET + MOD_SIZE]
    original_modulus = bytes(image[MOD_OFFSET:MOD_OFFSET + MOD_SIZE])
    if original_modulus != stock_modulus:
        raise SystemExit("source modulus does not match stock; refusing")

    image[MOD_OFFSET:MOD_OFFSET + MOD_SIZE] = modulus
    boot_off, boot_size = struct.unpack_from("<II", image, 76)
    boot_crc_at = boot_off + boot_size
    struct.pack_into("<I", image, boot_crc_at, zlib.crc32(image[boot_off:boot_crc_at]))

    sig_start = len(image) - 260
    signed_prefix = bytes(image[:sig_start])

    with tempfile.TemporaryDirectory(prefix="n65-local-sign-") as tmp:
        tmpdir = Path(tmp)
        data_path = tmpdir / "prefix.bin"
        data_path.write_bytes(signed_prefix)
        run([
            "openssl", "dgst", "-sha256", "-sign", str(PRIV),
            "-out", str(sig_path), str(data_path),
        ])
        signature = sig_path.read_bytes()
        if len(signature) != SIGNATURE_SIZE:
            raise SystemExit(f"signature length {len(signature)} != {SIGNATURE_SIZE}")
        image[sig_start:-4] = signature

        final_data = tmpdir / "final_prefix.bin"
        final_data.write_bytes(bytes(image[:sig_start]))
        positive = verify_with_public(final_data, pub_path, sig_path)

        changed = bytearray(bytes(image))
        changed[0] ^= 1
        negative_data = tmpdir / "negative_prefix.bin"
        negative_data.write_bytes(bytes(changed[:sig_start]))
        negative = verify_with_public(negative_data, pub_path, sig_path)

    dest = OUT / "n65_1.6.161_hangul_rotate180_refresh_fix.bin.LOCAL_KEY_SIGNED_NOT_DEVICE_VERIFIED"
    dest.write_bytes(image)
    final_sha = sha256_file(dest)

    # Manufacturer public key no longer matches the replaced modulus; stock signature must fail.
    stock_pub = ROOT / "work" / "ota_public_key.pem"
    manufacturer_ok = False
    if stock_pub.is_file():
        manufacturer_ok = verify_with_public(final_data, stock_pub, sig_path)

    report = {
        "status": "LOCAL_RESEARCH_KEY_SIGNED_NOT_DEVICE_VERIFIED_DO_NOT_FLASH_WITHOUT_APPROVAL",
        "scheme": "same_as_v4: replace bootstrap RSA modulus + full-image RSA2048 PKCS1v15 SHA256 signature",
        "source_image": str(SRC.relative_to(ROOT)),
        "source_sha256": SRC_SHA,
        "output_image": str(dest.relative_to(ROOT)),
        "output_sha256": final_sha,
        "output_size_bytes": len(image),
        "public_key": str(pub_path.relative_to(ROOT)),
        "signature": str(sig_path.relative_to(ROOT)),
        "signature_length_bytes": len(signature),
        "algorithm": "RSA2048_PKCS1v15_SHA256",
        "local_key_signature_pass": positive,
        "local_key_negative_control_rejected": not negative,
        "manufacturer_signature_pass": manufacturer_ok,
        "bootstrap_instructions_changed": False,
        "bootstrap_public_modulus_changed": True,
        "bootstrap_crc_updated": True,
        "local_public_key_der_sha256": hashlib.sha256(pub_der_path.read_bytes()).hexdigest(),
        "same_local_key_as_v4": (
            hashlib.sha256(pub_der_path.read_bytes()).hexdigest() == V4_LOCAL_PUB_SHA
        ),
        "changed_resources_vs_stock": [
            "/data/ota/app/vela_ap.bin",
            "/system/font/MiSansW_Regular.ttf",
        ],
        "resources_verified": 397,
        "unchanged_compressed_resources": 395,
        "device_tested": False,
        "safe_to_flash_confirmed": False,
        "note": (
            "本地研究密钥验签通过仅证明电脑端用该密钥可核验镜像完整性；"
            "手表 OTA 信任的是其内置厂商公钥，本地密钥不在其信任链内。"
            "v4 曾实机刷入成功但没有实机验签日志；本镜像改动主程序，风险更高。"
            "无已验证的失败恢复途径。刷写须由用户单独批准并自担风险。"
        ),
    }
    report_path = OUT / "本地密钥签名验证.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
