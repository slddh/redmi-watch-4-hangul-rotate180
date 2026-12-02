"""Compile the output-only rotation routine and exercise its ARM instructions."""

import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from check_rotate180_framebuffer import load_ap, touch, V5_NAME
from unicorn import UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, UC_PROT_ALL, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1,
    UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP,
)

CODE = 0x100000
RETURN = 0x100F00
DATA = 0x20000000
SOURCE = 0x20100000
OUTPUT_A = 0x20200000
OUTPUT_B = 0x20300000
FRAME_SPACE = 0xC0000
PADDING = 0xD3
FORMATS = (16, 24, 32)


def llvm_tool(name):
    installed = shutil.which(name)
    if installed:
        return installed
    return str(Path(os.environ["ProgramFiles"]) / "LLVM" / "bin" / (name + ".exe"))


def build_symbols(symbol_names):
    source = Path(__file__).with_name("rotate180_present32.c")
    with tempfile.TemporaryDirectory(prefix="watch4-rotate180-") as tmp:
        obj = Path(tmp) / "present.o"
        subprocess.run([
            llvm_tool("clang"), "--target=arm-none-eabi", "-mcpu=cortex-m33",
            "-mthumb", "-std=c11", "-Os", "-ffreestanding", "-fno-builtin",
            "-ffunction-sections", "-fno-strict-aliasing",
            "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-Wall",
            "-Wextra", "-Werror", "-c", str(source), "-o", str(obj),
        ], check=True)
        undefined = subprocess.check_output([llvm_tool("llvm-nm"), "--undefined-only", str(obj)])
        assert not undefined.strip(), undefined
        symbols = subprocess.check_output([llvm_tool("llvm-nm"), "--defined-only", str(obj)], text=True)
        code_by_symbol = {}
        for symbol in symbol_names:
            assert f"00000000 T {symbol}" in symbols, symbols
            binary = Path(tmp) / f"{symbol}.bin"
            subprocess.run([
                llvm_tool("llvm-objcopy"), f"--only-section=.text.{symbol}",
                "-O", "binary", str(obj), str(binary),
            ], check=True)
            code_by_symbol[symbol] = binary.read_bytes()
        return code_by_symbol


def build():
    names = {bits: f"rotate180_present{bits}" for bits in FORMATS}
    code_by_symbol = build_symbols(names.values())
    return {bits: code_by_symbol[symbol] for bits, symbol in names.items()}


def make_machine(code):
    machine = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    assert len(code) < RETURN - CODE
    machine.mem_map(CODE, 0x1000, UC_PROT_ALL)
    machine.mem_write(CODE, code)
    machine.mem_map(DATA, 0x2000)
    for address in (SOURCE, OUTPUT_A, OUTPUT_B):
        machine.mem_map(address, FRAME_SPACE)
    return machine


def present(machine, source, destination, width, height):
    machine.mem_write(DATA, struct.pack("<6I", *source, *destination))
    machine.reg_write(UC_ARM_REG_R0, DATA)
    machine.reg_write(UC_ARM_REG_R1, DATA + 12)
    machine.reg_write(UC_ARM_REG_R2, width)
    machine.reg_write(UC_ARM_REG_R3, height)
    machine.reg_write(UC_ARM_REG_SP, DATA + 0x1FF0)
    machine.reg_write(UC_ARM_REG_LR, RETURN | 1)
    machine.emu_start(CODE | 1, RETURN, count=5_000_000)
    assert machine.reg_read(UC_ARM_REG_PC) == RETURN
    return machine.reg_read(UC_ARM_REG_R0)


def check_frames(code, pixel_bytes, width, height, source_padding, output_padding):
    machine = make_machine(code)
    source_stride, output_stride = width + source_padding, width + output_padding
    source_size, output_size = source_stride * height, output_stride * height
    logical = bytearray([PADDING]) * (source_size * pixel_bytes)
    for y in range(height):
        for x in range(width):
            start = (y * source_stride + x) * pixel_bytes
            pixel = (y * width + x) * 0x105A4D + 0xE62375
            logical[start:start + pixel_bytes] = struct.pack("<I", pixel & 0xFFFFFFFF)[:pixel_bytes]
    blank = bytearray([PADDING]) * ((output_size + 2) * pixel_bytes)
    for address in (OUTPUT_A, OUTPUT_B):
        machine.mem_write(address, bytes(blank))

    for index, address in enumerate((OUTPUT_A, OUTPUT_B, OUTPUT_A)):
        # Later frames change only one logical pixel. Frame 3 reuses output A.
        logical[(index % width) * pixel_bytes] ^= 0xBD
        machine.mem_write(SOURCE, bytes(logical))
        source_view = (SOURCE, source_stride, source_size)
        output_view = (address + pixel_bytes, output_stride, output_size)
        assert present(machine, source_view, output_view, width, height) == 1
        assert machine.mem_read(SOURCE, len(logical)) == logical
        expected = blank[:]
        for y in range(height):
            for x in range(width):
                start = (y * source_stride + x) * pixel_bytes
                target = (1 + (height - 1 - y) * output_stride + width - 1 - x) * pixel_bytes
                expected[target:target + pixel_bytes] = logical[start:start + pixel_bytes]
        assert machine.mem_read(address, len(expected)) == expected
    return width * height * 3


def check_invalid_views(code):
    machine = make_machine(code)
    data = struct.pack("<40I", *range(40))
    machine.mem_write(SOURCE, data)
    machine.mem_write(OUTPUT_A, data)
    source = (SOURCE, 8, 40)
    output = (OUTPUT_A, 8, 40)
    cases = (
        (source, (SOURCE + 4, 8, 39), 6, 4),
        (source, (OUTPUT_A, 5, 40), 6, 4),
        (source, (OUTPUT_A, 8, 29), 6, 4),
        (source, (OUTPUT_A + 1, 8, 40), 6, 4),
        (source, output, 0, 4),
        (source, output, 6, 0),
        ((0, 8, 40), output, 6, 4),
        ((0xFFFFFFC0, 8, 40), output, 6, 4),
        ((SOURCE, 0x40000000, 0xFFFFFFFF), output, 6, 2),
    )
    for sample in cases:
        assert present(machine, *sample) == 0
        assert machine.mem_read(SOURCE, len(data)) == data
        assert machine.mem_read(OUTPUT_A, len(data)) == data
    return len(cases)


def main():
    code_by_format = build()
    configurations = ((4, 3, 2, 3), (1, 1, 0, 0), (3, 5, 1, 0), (390, 450, 2, 6))
    checked = {
        bits: sum(check_frames(code, bits // 8, *dimensions) for dimensions in configurations)
        for bits, code in code_by_format.items()
    }
    rejected = check_invalid_views(code_by_format[32])
    original_ap, _ = load_ap(V5_NAME)
    points = [(0, 0), (389, 0), (0, 449), (389, 449), (194, 224)]
    for x, y in points:
        # direct + 180 + antialiasing, with LVGL's in-place rotation disabled
        assert touch(original_ap, 0x29, (x, y), 390, 450) == (389 - x, 449 - y)
    print(json.dumps({
        "scope": "isolated ARM output function and original firmware pointer mapping",
        "arm_text": {
            bits: {"bytes": len(code), "sha256": hashlib.sha256(code).hexdigest()}
            for bits, code in code_by_format.items()
        },
        "frames_checked_per_size": 3,
        "frame_sizes": [list(values[:2]) for values in configurations],
        "output_pixels_checked_by_format": checked,
        "invalid_inputs_rejected": rejected,
        "touch_points_with_software_rotation_disabled": len(points),
    }, indent=2))


if __name__ == "__main__":
    main()
