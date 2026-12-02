"""Build an unsigned AP-only boot rotation delta and replay its patched code."""

import argparse
import json
import subprocess
import struct
import tempfile
from pathlib import Path

from check_rotate180_framebuffer import V4_NAME, load_ap
from check_rotate180_present32 import llvm_tool
from rotate180_boot_assets import (
    AP_SHA256, HEIGHT, STARTUP_ASSET, STARTUP_SHA256, WIDTH, board_render,
    change_board_assets, digest, rotate_pixels, startup_render,
)
from trace_rotate180_output import RAM, STACK, machine_for, run
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R4, UC_ARM_REG_R7, UC_ARM_REG_SP

DRAW_START, SUBMIT_START, ERROR_START = 0x25AB7C, 0x25AC8A, 0x25ACAA


def build_patch():
    source = Path(__file__).with_name("rotate180_startup_thumb.S")
    with tempfile.TemporaryDirectory(prefix="n65-boot-rot-") as directory:
        obj, raw = (Path(directory) / name for name in ("boot.o", "boot.raw"))
        subprocess.run([
            llvm_tool("clang"), "--target=arm-none-eabi", "-mcpu=cortex-m33",
            "-mthumb", "-c", str(source), "-o", str(obj),
        ], check=True)
        relocations = subprocess.check_output([llvm_tool("llvm-readobj"), "-r", str(obj)], text=True)
        assert "Relocations [\n]" in relocations, relocations
        subprocess.run([
            llvm_tool("llvm-objcopy"), "--only-section=.text.boot_draw_180",
            "-O", "binary", str(obj), str(raw),
        ], check=True)
        compiled = raw.read_bytes()
        assert len(compiled) == ERROR_START - DRAW_START
        tail = compiled[SUBMIT_START - DRAW_START:]
        assert tail == bytes(len(tail))
        return compiled[:SUBMIT_START - DRAW_START]


def expected_rotated_display(frame, stride, pixel_bytes):
    active_bytes = WIDTH * pixel_bytes
    row_bytes = stride * pixel_bytes
    rows = [frame[i:i + row_bytes] for i in range(0, len(frame), row_bytes)]
    assert len(rows) == HEIGHT
    return b"".join(
        rotate_pixels(source[:active_bytes], pixel_bytes) + target[active_bytes:]
        for source, target in zip(reversed(rows), rows)
    )


def check_unsupported_format(ap):
    machine = machine_for(ap)
    context = RAM + 0x100
    plane_info = RAM + 0x200
    machine.mem_write(context, struct.pack("<I", plane_info))
    machine.mem_write(plane_info + 27, bytes([24]))
    machine.reg_write(UC_ARM_REG_R0, context)
    machine.reg_write(UC_ARM_REG_SP, STACK)
    run(machine, DRAW_START, ERROR_START)
    assert machine.reg_read(UC_ARM_REG_R4) == context
    assert machine.reg_read(UC_ARM_REG_R7) == STACK - 48


def verified_image(ap, image_pixels):
    patch = build_patch()
    ap_with_logos, board_ranges = change_board_assets(ap)
    combined = ap_with_logos[:DRAW_START] + patch + ap_with_logos[SUBMIT_START:]
    assert combined[SUBMIT_START:ERROR_START + 22] == ap[SUBMIT_START:ERROR_START + 22]
    assert len(combined) == len(ap)
    for choice in (0, 1):
        stock = board_render(ap, choice)
        actual = board_render(combined, choice)
        assert stock != actual and actual == rotate_pixels(stock, 3)
    scenarios = []
    for bits in (16, 32):
        for stride in (WIDTH, WIDTH + 8):
            stock = startup_render(ap, image_pixels, bits, stride)
            rotated = startup_render(combined, image_pixels, bits, stride)
            assert rotated == expected_rotated_display(stock, stride, bits // 8)
            assert stock != rotated
            scenarios.append({"bits_per_pixel": bits, "stride_pixels": stride,
                              "checked_pixels": WIDTH * HEIGHT})

    # Unexpected geometry must reach the existing submission without drawing.
    unchanged = bytes(range(0x31, 0x35)) * (WIDTH * HEIGHT)
    odd_context = startup_render(combined, image_pixels, 32, geometry=(134, 165, 254, 285))
    assert odd_context == unchanged
    check_unsupported_format(ap)
    check_unsupported_format(combined)
    return combined, board_ranges, patch, scenarios


def write_exact(path, content):
    if path.exists():
        assert path.read_bytes() == content, f"Existing output differs: {path}"
        return
    with path.open("xb") as output:
        output.write(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path, help="Keep the unsigned delta and its manifest")
    args = parser.parse_args()
    ap, source_package = load_ap(V4_NAME)
    startup_asset, _ = load_ap(V4_NAME, STARTUP_ASSET)
    assert digest(ap) == AP_SHA256 and digest(startup_asset) == STARTUP_SHA256
    combined, board_ranges, patch, scenarios = verified_image(ap, startup_asset[4:])
    result = {
        "scope": "N65 v4 unsigned AP boot display delta only",
        "base_v4_sha256": source_package,
        "base_ap_sha256": digest(ap),
        "patched_raw_ap_sha256": digest(combined),
        "board_logo_ranges": board_ranges,
        "startup_code_range": {
            "offset": f"{DRAW_START:#x}", "length": len(patch),
            "original_sha256": digest(ap[DRAW_START:SUBMIT_START]), "replacement_sha256": digest(patch),
            "preserved_submit_offset": f"{SUBMIT_START:#x}",
        },
        "stock_startup_asset_sha256": digest(startup_asset),
        "board_logo_screen_replays": 2,
        "startup_screen_replays": scenarios,
        "unexpected_geometry_skips_drawing": True,
        "original_submission_and_calling_convention_preserved_in_replay": True,
        "unsupported_depth_reaches_original_error_handler": True,
    }
    if args.write is not None:
        args.write.mkdir(parents=True, exist_ok=True)
        write_exact(args.write / "ap_startup_draw.rot180.delta", patch)
        write_exact(args.write / "boot_ap_delta.json", json.dumps(result, indent=2).encode() + b"\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
