"""Build and test the unsigned N65 AP correction for v5's partial refresh bug."""

import argparse
import json
import struct
import subprocess
import tempfile
from pathlib import Path

from build_rotate180_ap_rounder import INITIALIZATION_START, thumb_call
from check_rotate180_framebuffer import IMAGE_BASE, V4_NAME, V5_NAME, configure_display, load_ap, touch
from check_rotate180_present32 import llvm_tool
from rotate180_boot_assets import (
    AP_SHA256, STARTUP_ASSET, STARTUP_SHA256, board_render, digest, startup_render,
)
from trace_rotate180_output import (
    FRAME0, FRAME1, PAN, PLANE_YOFFSET, RAM, STACK, UPDATE,
    initialize_fbdev, intercept_ioctl, put_word, run, word,
)
from verify_rotate180_boot_ap import DRAW_START, SUBMIT_START, verified_image, write_exact
from verify_rotate180_fullredraw import (
    DISPLAY, DRAW_BUF, DRAW_CONTEXT, DRIVER, FULL, HEIGHT, PIXELS, SAMPLE,
    WIDTH, configured_machine, count, invalidate, replay, select_clip, synthetic_redraw,
)
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
    UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_FP, UC_ARM_REG_SP,
)


WRAPPER = 0x25AC20
FLUSH_ENTRY = 0x54EF4
FLUSH_READY = 0x42AA8
FONT = "/system/font/MiSansW_Regular.ttf"
V5_PACKAGE_SHA256 = "74de191cc5da1eedf4e50a6a61f11c205beb94b5e0e8f43641ab84caf71d351d"
FLAGS = 0x2B
STATE = RAM + 0x500


def branch(origin, target):
    first, second = struct.unpack("<2H", thumb_call(origin, target))
    return struct.pack("<2H", first, second & ~0x4000)


def assemble_wrapper():
    source = Path(__file__).with_name("rotate180_ap_flush_thumb.S")
    with tempfile.TemporaryDirectory(prefix="n65-rotate-flush-") as directory:
        obj, raw = (Path(directory) / name for name in ("flush.o", "flush.raw"))
        subprocess.run([
            llvm_tool("clang"), "--target=arm-none-eabi", "-mcpu=cortex-m33",
            "-mthumb", "-c", str(source), "-o", str(obj),
        ], check=True)
        relocations = subprocess.check_output([llvm_tool("llvm-readobj"), "-r", str(obj)], text=True)
        assert "Relocations [\n]" in relocations, relocations
        subprocess.run([
            llvm_tool("llvm-objcopy"), "--only-section=.text.n65_rotate_flush",
            "-O", "binary", str(obj), str(raw),
        ], check=True)
        compiled = raw.read_bytes()
    assert len(compiled) == 104 and compiled[-8:] == bytes.fromhex("aff30080aff30080")
    return compiled[:-8] + branch(WRAPPER + 96, FLUSH_ENTRY + 4) + branch(WRAPPER + 100, FLUSH_READY)


def patch_ap(original, boot):
    decoder = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    wrapper = assemble_wrapper()
    for origin, target in ((FLUSH_ENTRY, WRAPPER), (WRAPPER + 96, FLUSH_ENTRY + 4),
                           (WRAPPER + 100, FLUSH_READY)):
        instruction = next(decoder.disasm(branch(origin, target), origin))
        assert instruction.mnemonic == "b.w" and int(instruction.op_str[1:], 16) == target
    assert original[FLUSH_ENTRY:FLUSH_ENTRY + 4] == bytes.fromhex("2de9f04f")
    original_flags = bytes.fromhex("23f0410343f00103")
    assert original[INITIALIZATION_START:INITIALIZATION_START + 8] == original_flags
    flag_patch = bytes.fromhex("23f0770343f02303")  # bic #0x77; orr #0x23
    assert WRAPPER + len(wrapper) <= SUBMIT_START
    assert boot[WRAPPER:WRAPPER + len(wrapper)] == bytes(len(wrapper))
    patched = bytearray(boot)
    patched[WRAPPER:WRAPPER + len(wrapper)] = wrapper
    patched[INITIALIZATION_START:INITIALIZATION_START + 8] = flag_patch
    patched[FLUSH_ENTRY:FLUSH_ENTRY + 4] = branch(FLUSH_ENTRY, WRAPPER)
    assert len(patched) == len(original)
    return bytes(patched)


def setup_machine(image, double_buffer=True):
    machine = configured_machine(image, None)
    machine.mem_map(FRAME1, 0xC0000)
    machine.mem_write(DRIVER + 0x10, b"\x08")
    machine.reg_write(UC_ARM_REG_R4, DRIVER - 0x1C)
    run(machine, 0x5520C, 0x5521E)
    assert machine.mem_read(DRIVER + 0x10, 1) == bytes([FLAGS])
    assert word(machine, DRIVER + 0x18) == 0
    for address, value in ((DRIVER + 0x14, (IMAGE_BASE + FLUSH_ENTRY) | 1),
                           (DRIVER + 0x70, STATE), (DRAW_BUF, FRAME0),
                           (DRAW_BUF + 4, FRAME1 if double_buffer else 0),
                           (DRAW_BUF + 0x0C, PIXELS)):
        put_word(machine, address, value)
    initialize_fbdev(machine, STATE)
    put_word(machine, STATE + 0x90, DISPLAY)
    if not double_buffer:
        machine.mem_write(STATE + 0x1DC, b"\x00")
    for frame in (FRAME0, FRAME1):
        machine.mem_write(frame + PIXELS * 4, b"end-of-frame")
    return machine


def flush(machine):
    # Enter after the renderer's GPU wait; retain LVGL's final-area handling,
    # callback and bank switch, as well as the original fbdev ioctl sequence.
    machine.reg_write(UC_ARM_REG_R4, DRAW_CONTEXT)
    machine.reg_write(UC_ARM_REG_R5, DISPLAY)
    machine.reg_write(UC_ARM_REG_R7, STACK)
    machine.reg_write(UC_ARM_REG_SP, STACK)
    machine.reg_write(UC_ARM_REG_FP, DRAW_BUF)
    put_word(machine, STACK + 0x44, DISPLAY)
    machine.emu_start((IMAGE_BASE + 0x1F8C0) | 1, IMAGE_BASE + 0x1F958, count=2_000_000)
    assert machine.reg_read(UC_ARM_REG_PC) == IMAGE_BASE + 0x1F958
    assert word(machine, DRAW_BUF + 0x10) == 0  # original flush_ready cleared busy


def verify_frames(image, double_buffer):
    machine = setup_machine(image, double_buffer)
    submitted = []
    pixels = list(range(PIXELS))

    def capture(uc, request, _argument, _event):
        if request == UPDATE:
            bank = word(uc, STATE + 0x98)
            wanted = struct.pack(f"<{PIXELS}I", *reversed(pixels))
            assert uc.mem_read(bank, len(wanted)) == wanted
            submitted.append(bank)
        return 0

    events = intercept_ioctl(machine, IMAGE_BASE + 0x64624, capture)
    stages = (
        (FULL,), (SAMPLE, (21, 22, 24, 25)), ((0, 0, 0, 0),),
        ((WIDTH - 1, HEIGHT - 1, WIDTH + 7, HEIGHT + 9),),
        ((-1, -1, 4, 4), (194, 224, 195, 225)), ((17, 9, 17, 9),),
    )
    expected_events = []
    for number, rectangles in enumerate(stages):
        invalidate(machine, None)
        invalidate(machine, (-10, -10, -2, -1))
        assert count(machine) == 0
        for x1, y1, x2, y2 in rectangles:
            invalidate(machine, (x1, y1, x2, y2))
            position = max(0, y1) * WIDTH + max(0, x1)
            pixels[position] = 0xABCDEF + number + position
        assert count(machine) == 1
        assert select_clip(machine, full_refresh=True) == FULL
        active = word(machine, DRAW_BUF + 8)
        use_second = double_buffer and number % 2
        assert active == (FRAME1 if use_second else FRAME0)
        assert active == word(machine, STATE + 0x98), (number, hex(active), hex(word(machine, STATE + 0x98)))
        logical = struct.pack(f"<{PIXELS}I", *pixels)
        synthetic_redraw(machine, FULL, logical)
        flush(machine)
        plane_offset = PLANE_YOFFSET if use_second else 0
        expected_events.append([UPDATE, 0, plane_offset, WIDTH, HEIGHT])
        if double_buffer:
            expected_events.append([PAN, plane_offset])
        for frame in (FRAME0, FRAME1):
            assert machine.mem_read(frame + PIXELS * 4, 12) == b"end-of-frame"
    assert events == expected_events
    assert len(submitted) == len(stages)
    return {"frames": len(stages), "matching_pixels": len(stages) * PIXELS,
            "bank_sequence": ["A" if bank == FRAME0 else "B" for bank in submitted]}


def verify_guard(image):
    checked = []
    for case in ("partial_area", "nonfinal_flush", "wrong_bank", "undersized_buffer",
                 "null_bank", "unaligned_bank"):
        machine = setup_machine(image)
        put_word(machine, DRAW_BUF + 0x10, 1)
        put_word(machine, DRAW_BUF + 0x14, int(case != "nonfinal_flush"))
        if case == "undersized_buffer":
            put_word(machine, DRAW_BUF + 0x0C, PIXELS - 1)
        coords = SAMPLE if case == "partial_area" else FULL
        area_address = STACK + 0x60
        machine.mem_write(area_address, struct.pack("<4h", *coords))
        data = struct.pack(f"<{PIXELS}I", *range(PIXELS))
        for bank in (FRAME0, FRAME1):
            machine.mem_write(bank, data)
        machine.reg_write(UC_ARM_REG_R0, DRIVER)
        machine.reg_write(UC_ARM_REG_R1, area_address)
        bank = {"wrong_bank": FRAME1, "null_bank": 0, "unaligned_bank": FRAME0 + 1}.get(case, FRAME0)
        if case in {"null_bank", "unaligned_bank"}:
            put_word(machine, STATE + 0x98, bank)
        machine.reg_write(UC_ARM_REG_R2, bank)
        exit_address = IMAGE_BASE + FLUSH_ENTRY - 2
        machine.reg_write(UC_ARM_REG_LR, exit_address | 1)
        events = intercept_ioctl(machine, IMAGE_BASE + 0x64624)
        machine.emu_start((IMAGE_BASE + FLUSH_ENTRY) | 1, exit_address, count=500)
        assert machine.reg_read(UC_ARM_REG_PC) == exit_address
        assert not events and word(machine, DRAW_BUF + 0x10) == 0
        assert machine.mem_read(FRAME0, len(data)) == machine.mem_read(FRAME1, len(data)) == data
        checked.append(case)
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path, help="Save raw AP deltas, excluding any OTA container")
    args = parser.parse_args()
    original, package = load_ap(V4_NAME)
    baseline, baseline_package = load_ap(V5_NAME)
    startup, _ = load_ap(V4_NAME, STARTUP_ASSET)
    font, _ = load_ap(V4_NAME, FONT)
    comparison_font, _ = load_ap(V5_NAME, FONT)
    assert digest(original) == AP_SHA256 and digest(startup) == STARTUP_SHA256
    assert baseline_package == V5_PACKAGE_SHA256
    assert font == comparison_font
    boot, board_ranges, _, boot_tests = verified_image(original, startup[4:])
    patched = patch_ap(original, boot)
    ranges = [(item["raw_ap_offset"], item["length"]) for item in board_ranges]
    ranges.extend((hex(offset), size) for offset, size in (
        (DRAW_START, SUBMIT_START - DRAW_START), (INITIALIZATION_START, 8),
        (FLUSH_ENTRY, 4),
    ))
    artifacts = []
    for offset, size in ranges:
        start = int(offset, 16)
        after = patched[start:start + size]
        name = f"ap_{offset}.rot180.delta"
        artifacts.append((name, start, size, after))
    reloaded = bytearray(original)
    for _, start, size, after in artifacts:
        reloaded[start:start + size] = after
    assert bytes(reloaded) == patched
    patched = bytes(reloaded)

    assert configure_display(baseline) == (0x2C, 0x2D)
    controls = replay(baseline, None)
    double_buffer = verify_frames(patched, True)
    single_buffer = verify_frames(patched, False)
    guarded = verify_guard(patched)
    for choice in (0, 1):
        assert board_render(patched, choice) == board_render(boot, choice)
    for case in boot_tests:
        inputs = (startup[4:], case["bits_per_pixel"], case["stride_pixels"])
        assert startup_render(patched, *inputs) == startup_render(boot, *inputs)
    points = ((0, 0), (389, 0), (0, 449), (389, 449), (135, 165), (195, 225))
    for x, y in points:
        assert touch(patched, FLAGS, (x, y), WIDTH, HEIGHT) == (WIDTH - 1 - x, HEIGHT - 1 - y)
    result = {
        "scope": "Unsigned N65 AP byte corrections. No OTA container or device test.",
        "v4_package_sha256": package,
        "v5_package_sha256": baseline_package,
        "base_ap_sha256": digest(original),
        "patched_ap_sha256": digest(patched),
        "preserved_hangul_font_sha256": digest(font),
        "v5_wrong_pixels_on_second_frame": controls["second_frame_wrong_pixels"],
        "lvgl_builtin_software_rotation": False,
        "double_buffer": double_buffer, "single_buffer": single_buffer,
        "guarded_invalid_submissions": guarded, "touch_coordinate_samples": len(points),
        "boot_logo_cases": 2, "startup_frame_cases": boot_tests,
        "deltas": [{"file": name, "offset": hex(start), "size": size,
                    "before_sha256": digest(original[start:start + size]),
                    "after_sha256": digest(after)} for name, start, size, after in artifacts],
    }
    if args.write is not None:
        args.write.mkdir(parents=True, exist_ok=True)
        for name, _, _, after in artifacts:
            write_exact(args.write / name, after)
        write_exact(args.write / "ap_flush_delta.json", json.dumps(result, indent=2).encode() + b"\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
