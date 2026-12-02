"""Prepare and verify the boot logo changes for N65 1.6.161."""

import argparse
import hashlib
import json
import struct
from pathlib import Path

from check_rotate180_framebuffer import IMAGE_BASE, V4_NAME, load_ap
from trace_rotate180_output import RAM, STACK, machine_for
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
    UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_R8,
    UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11, UC_ARM_REG_SP,
)

DATA_ALIAS = 0x3BFF1C2C
BOARD_CHOICES = (0x4DAA8C, 0x4DAA88)
AP_SHA256 = "9e5548876c79c43c689745ab0289d1b21b9d087d7aabe993571e9ac8b10e181b"
STARTUP_SHA256 = "0a7ff22b89f96b155b1524ccc26985edcc15349a82cc13381caf161d3a7511de"
WIDTH, HEIGHT = 390, 450
FRAME = 0x21000000
ASSET = 0x21100000
STARTUP_ASSET = "/system/image/miui_logo.bin"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def word(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


def image_shape(word_value):
    return (word_value >> 10) & 0x7FF, (word_value >> 21) & 0x7FF


def rotate_pixels(data, pixel_bytes):
    assert pixel_bytes > 0 and len(data) % pixel_bytes == 0
    if pixel_bytes == 1:
        return data[::-1]
    return b"".join(data[i:i + pixel_bytes]
                    for i in range(len(data) - pixel_bytes, -1, -pixel_bytes))


def change_board_assets(image):
    changed = bytearray(image)
    matches = []
    for pool_offset, expected in zip(BOARD_CHOICES, ((256, 90), (384, 90))):
        descriptor = word(image, pool_offset) - DATA_ALIAS
        header, palette, indices = struct.unpack_from("<III", image, descriptor)
        width, height = image_shape(header)
        assert (width, height) == expected
        index_offset = indices - DATA_ALIAS
        stop = index_offset + width * height
        assert 0 <= palette - DATA_ALIAS < index_offset < stop <= len(image)
        before = image[index_offset:stop]
        after = rotate_pixels(before, 1)
        assert before != after
        changed[index_offset:stop] = after
        matches.append({
            "choice": len(matches), "width": width, "height": height,
            "raw_ap_offset": f"{index_offset:#x}", "length": len(after),
            "indices_sha256_before": digest(before), "indices_sha256_after": digest(after),
        })
    allowed = [(int(row["raw_ap_offset"], 16), row["length"]) for row in matches]
    assert all(a == b or any(start <= i < start + size for start, size in allowed)
               for i, (a, b) in enumerate(zip(image, changed)))
    return bytes(changed), matches


def board_render(image, choice):
    machine = machine_for(image)
    base = DATA_ALIAS & ~0xFFF
    size = (DATA_ALIAS - base + len(image) + 0xFFF) & ~0xFFF
    machine.mem_map(base, size)
    machine.mem_write(DATA_ALIAS, image)
    machine.mem_map(FRAME, 0x90000)
    frame_bytes = WIDTH * HEIGHT * 3
    machine.mem_write(FRAME, b"\x11\x22\x33" * (WIDTH * HEIGHT))
    machine.reg_write(UC_ARM_REG_R6, choice)
    machine.reg_write(UC_ARM_REG_R7, STACK)
    machine.mem_write(STACK + 6, struct.pack("<HH", WIDTH, HEIGHT))
    machine.mem_write(STACK + 0xC, struct.pack("<I", FRAME))
    machine.mem_write(STACK + 0x14, struct.pack("<H", WIDTH * 3))
    machine.emu_start((IMAGE_BASE + 0x4DA9C2) | 1, IMAGE_BASE + 0x4DAA5A, count=3_000_000)
    assert machine.reg_read(UC_ARM_REG_PC) == IMAGE_BASE + 0x4DAA5A
    return bytes(machine.mem_read(FRAME, frame_bytes))


def startup_render(image, pixels, bits_per_pixel, stride=WIDTH, geometry=(135, 165, 255, 285)):
    machine = machine_for(image)
    machine.mem_map(FRAME, 0xC0000)
    machine.mem_map(ASSET, 0x10000)
    pixel_bytes = bits_per_pixel // 8
    frame_bytes = stride * HEIGHT * pixel_bytes
    background = bytes(range(0x31, 0x31 + pixel_bytes))
    row = background * WIDTH + b"\xE7" * ((stride - WIDTH) * pixel_bytes)
    machine.mem_write(FRAME, row * HEIGHT)
    machine.mem_write(ASSET, pixels)
    plane_info = RAM + 0x100
    context = RAM + 0x180
    machine.mem_write(plane_info, struct.pack("<I", 9))
    machine.mem_write(plane_info + 4, struct.pack("<I", FRAME))
    machine.mem_write(plane_info + 0xA, struct.pack("<H", stride))
    machine.mem_write(plane_info + 0x1B, bytes([bits_per_pixel]))
    machine.mem_write(context, struct.pack("<II4H", plane_info, ASSET, *geometry))
    machine.reg_write(UC_ARM_REG_R0, context)
    machine.reg_write(UC_ARM_REG_SP, STACK)
    saved_registers = (UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7,
                       UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11)
    sentinels = [0x1A250000 + reg for reg in saved_registers]
    for reg, value in zip(saved_registers, sentinels):
        machine.reg_write(reg, value)
    return_address = IMAGE_BASE + 0x25AB78
    machine.reg_write(UC_ARM_REG_LR, return_address | 1)

    def copy_row(uc, *_):
        dst, src, size = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        assert size == 120 * pixel_bytes
        uc.mem_write(dst, bytes(uc.mem_read(src, size)))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    address = IMAGE_BASE + 0x1F3C60
    machine.hook_add(UC_HOOK_CODE, copy_row, begin=address, end=address)
    submissions = []

    def submit(uc, *_):
        fd, request, arg = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        assert (fd, request, arg) == (9, 0x2816, plane_info + 0x10)
        assert bytes(uc.mem_read(arg + 0x18, 4)) == bytes(4)
        submissions.append(request)
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    address = IMAGE_BASE + 0x4B9170
    machine.hook_add(UC_HOOK_CODE, submit, begin=address, end=address)
    machine.emu_start((IMAGE_BASE + 0x25AB7C) | 1, return_address, count=150_000)
    assert machine.reg_read(UC_ARM_REG_PC) == return_address
    assert machine.reg_read(UC_ARM_REG_SP) == STACK
    assert [machine.reg_read(reg) for reg in saved_registers] == sentinels
    assert submissions == [0x2816]
    return bytes(machine.mem_read(FRAME, frame_bytes))


def verify(ap, rotated_ap, startup, rotated_startup, rotated_startup16):
    for choice in range(2):
        original = board_render(ap, choice)
        rotated = board_render(rotated_ap, choice)
        assert original != rotated and rotate_pixels(original, 3) == rotated, choice
    original = startup_render(ap, startup[4:], 32)
    rotated = startup_render(ap, rotated_startup[4:], 32)
    assert original != rotated and rotate_pixels(original, 4) == rotated

    # The 16-bit fallback consumes only the first half of the same input.
    # Confirm why the 32-bit replacement cannot also serve this branch.
    original16 = startup_render(ap, startup[4:], 16)
    wrong16 = startup_render(ap, rotated_startup[4:], 16)
    assert rotate_pixels(original16, 2) != wrong16
    correct16 = startup_render(ap, rotated_startup16, 16)
    assert original16 != correct16 and rotate_pixels(original16, 2) == correct16


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path, help="Create an output directory for the unsigned assets")
    args = parser.parse_args()
    ap, package_hash = load_ap(V4_NAME)
    startup, _ = load_ap(V4_NAME, STARTUP_ASSET)
    assert digest(ap) == AP_SHA256 and digest(startup) == STARTUP_SHA256
    assert image_shape(word(startup, 0)) == (120, 120)
    assert (word(startup, 0) & 0x1F) == 5 and len(startup) == 4 + 120 * 120 * 4
    rotated_ap, ranges = change_board_assets(ap)
    rotated_startup = startup[:4] + rotate_pixels(startup[4:], 4)
    rotated_startup16 = rotate_pixels(startup[4:4 + 120 * 120 * 2], 2)
    verify(ap, rotated_ap, startup, rotated_startup, rotated_startup16)

    result = {
        "scope": "unsigned board logo deltas and 32-bit startup asset from N65 1.6.161 v4",
        "source_package_sha256": package_hash,
        "original_ap_sha256": digest(ap),
        "ap_with_rotated_board_logos_sha256": digest(rotated_ap),
        "board_ranges": ranges,
        "startup_original_sha256": digest(startup),
        "startup_32bit_replacement_sha256": digest(rotated_startup),
        "startup_16bit_raw_input_sha256": digest(rotated_startup16),
        "model_resolution": [WIDTH, HEIGHT],
        "verified": ["both stock board render paths with their real palettes",
                     "stock 32-bit startup drawing path",
                     "stock 16-bit startup drawing path with a separate raw input"],
        "startup_16bit_uses_same_asset": True,
        "startup_16bit_compatible_with_replacement": False,
    }
    if args.write is not None:
        args.write.mkdir(parents=True, exist_ok=True)
        outputs = {
            "miui_logo.32bit.rot180.bin": rotated_startup,
            "startup_logo.16bit.rot180.pixels": rotated_startup16,
            "boot_asset_rotation.json": json.dumps(result, indent=2).encode("utf-8") + b"\n",
        }
        for row in ranges:
            start = int(row["raw_ap_offset"], 16)
            outputs[f"ap_board_logo_{row['choice']}.indexed8.rot180.delta"] = rotated_ap[start:start + row["length"]]
        for name, data in outputs.items():
            output = args.write / name
            if output.exists():
                assert output.read_bytes() == data, f"Conflicting file: {output}"
            else:
                with output.open("xb") as handle:
                    handle.write(data)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
