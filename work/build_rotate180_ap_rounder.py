"""Build the unsigned normal-system AP rotation delta and verify it offline."""

import argparse
import json
import struct
import subprocess
import tempfile
from pathlib import Path

from check_rotate180_framebuffer import V4_NAME, load_ap, touch
from check_rotate180_present32 import build_symbols, llvm_tool
from rotate180_boot_assets import AP_SHA256, STARTUP_ASSET, STARTUP_SHA256, digest, startup_render
from verify_rotate180_boot_ap import DRAW_START, SUBMIT_START, verified_image, write_exact
from verify_rotate180_fullredraw import (
    DRIVER, HEIGHT, SYMBOL, WIDTH, configured_machine, replay,
)
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

INSTALLER_ADDRESS = 0x25AC20
INITIALIZATION_START = 0x55212
INITIALIZATION_END = 0x5521E


def assemble_installer():
    source = Path(__file__).with_name("rotate180_install_rounder_thumb.S")
    with tempfile.TemporaryDirectory(prefix="n65-rotation-install-") as directory:
        obj, raw = (Path(directory) / name for name in ("install.o", "install.raw"))
        subprocess.run([
            llvm_tool("clang"), "--target=arm-none-eabi", "-mcpu=cortex-m33",
            "-mthumb", "-c", str(source), "-o", str(obj),
        ], check=True)
        relocations = subprocess.check_output([llvm_tool("llvm-readobj"), "-r", str(obj)], text=True)
        assert "Relocations [\n]" in relocations, relocations
        subprocess.run([
            llvm_tool("llvm-objcopy"), "--only-section=.text.n65_install_rounder",
            "-O", "binary", str(obj), str(raw),
        ], check=True)
        code = raw.read_bytes()
        assert len(code) == 32
        return code


def thumb_call(origin, destination):
    delta = destination - (origin + 4)
    assert delta % 2 == 0 and -(1 << 24) <= delta < (1 << 24)
    encoded = delta & ((1 << 25) - 1)
    sign = (encoded >> 24) & 1
    i1, i2 = (encoded >> 23) & 1, (encoded >> 22) & 1
    j1, j2 = 1 ^ i1 ^ sign, 1 ^ i2 ^ sign
    first = 0xF000 | (sign << 10) | ((encoded >> 12) & 0x3FF)
    second = 0xD000 | (j1 << 13) | (j2 << 11) | ((encoded >> 1) & 0x7FF)
    return struct.pack("<2H", first, second)


def add_rounder(original, boot_only):
    decoder = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    original_instructions = list(decoder.disasm(
        original[INITIALIZATION_START:INITIALIZATION_END], INITIALIZATION_START,
    ))
    assert [(i.mnemonic, i.op_str) for i in original_instructions] == [
        ("bic", "r3, r3, #0x41"), ("orr", "r3, r3, #1"), ("strb.w", "r3, [r4, #0x2c]"),
    ]
    stock_setup = original[INITIALIZATION_START:INITIALIZATION_END]
    callback = build_symbols((SYMBOL,))[SYMBOL]
    installer = assemble_installer() + callback
    ending = INSTALLER_ADDRESS + len(installer)
    assert DRAW_START < INSTALLER_ADDRESS < ending < SUBMIT_START
    assert boot_only[INSTALLER_ADDRESS:ending] == bytes(len(installer))
    jump = thumb_call(INITIALIZATION_START, INSTALLER_ADDRESS) + b"\x00\xbf" * 4
    first = next(decoder.disasm(jump, INITIALIZATION_START))
    assert first.mnemonic == "bl" and int(first.op_str.removeprefix("#"), 16) == INSTALLER_ADDRESS
    patched = bytearray(boot_only)
    patched[INSTALLER_ADDRESS:ending] = installer
    patched[INITIALIZATION_START:INITIALIZATION_END] = jump
    return bytes(patched), stock_setup, jump, len(installer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path, help="Save unsigned AP deltas and the verification manifest")
    args = parser.parse_args()
    ap, package = load_ap(V4_NAME)
    startup, _ = load_ap(V4_NAME, STARTUP_ASSET)
    assert digest(ap) == AP_SHA256 and digest(startup) == STARTUP_SHA256
    boot, board_ranges, _, boot_tests = verified_image(ap, startup[4:])
    patched, before, after, installer_bytes = add_rounder(ap, boot)
    assert len(ap) == len(patched)
    full_redraw = replay(patched, None, installed=True)
    assert full_redraw["second_frame_wrong_pixels"] == 0
    driver_state = configured_machine(patched, None, installed=True)
    flags = driver_state.mem_read(DRIVER + 0x10, 1)[0]
    points = ((0, 0), (WIDTH - 1, 0), (0, HEIGHT - 1), (WIDTH - 1, HEIGHT - 1),
              (135, 165), (WIDTH // 2, HEIGHT // 2))
    for x, y in points:
        assert touch(patched, flags, (x, y), WIDTH, HEIGHT) == (WIDTH - 1 - x, HEIGHT - 1 - y)
    for bits in (16, 32):
        assert startup_render(patched, startup[4:], bits) == startup_render(boot, startup[4:], bits)

    startup_section = patched[DRAW_START:SUBMIT_START]
    result = {
        "scope": "unsigned N65 v4 AP delta; not an OTA or a device integration",
        "base_v4_sha256": package,
        "base_ap_sha256": digest(ap),
        "patched_ap_sha256": digest(patched),
        "board_ranges": board_ranges,
        "boot_and_rounder": {"offset": hex(DRAW_START), "size": len(startup_section),
                             "sha256": digest(startup_section)},
        "fbdev_initializer": {"offset": hex(INITIALIZATION_START), "size": len(after),
                              "before": before.hex(), "after": after.hex(),
                              "sha256": digest(after)},
        "installer_address": hex(INSTALLER_ADDRESS),
        "installer_and_callback_size": installer_bytes,
        "boot_render_cases": boot_tests,
        "full_redraw_with_firmware_initializer": full_redraw,
        "touch_points_using_the_installed_flags": len(points),
    }
    if args.write is not None:
        args.write.mkdir(parents=True, exist_ok=True)
        write_exact(args.write / "ap_boot_and_rounder.rot180.delta", startup_section)
        write_exact(args.write / "ap_fbdev_init.rot180.delta", after)
        write_exact(args.write / "ap_fullredraw_delta.json", json.dumps(result, indent=2).encode() + b"\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
