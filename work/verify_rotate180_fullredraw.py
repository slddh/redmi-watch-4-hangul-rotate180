"""Replay the alternative of widening N65 LVGL damage to the full screen."""

import json
import struct

from check_rotate180_framebuffer import IMAGE_BASE, V5_NAME, load_ap
from check_rotate180_present32 import build_symbols
from trace_rotate180_output import RAM, STACK, machine_for, put_word, run, word
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1,
    UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R7,
    UC_ARM_REG_R10, UC_ARM_REG_SP,
)

SYMBOL = "rotate180_full_frame_rounder"
ROUNDER = 0x100000
DISPLAY = RAM + 0x100
DRIVER = RAM + 0x2C0
DRAW_CONTEXT = RAM + 0x340
DRAW_BUF = RAM + 0x380
DISPLAY_POINTER = RAM + 0x3A0
DAMAGE = RAM + 0x3C0
FRAME = 0x21000000
WIDTH, HEIGHT = 390, 450
PIXELS = WIDTH * HEIGHT
FULL = (0, 0, WIDTH - 1, HEIGHT - 1)
SAMPLE = (7, 9, 11, 13)


def configured_machine(image, callback, factory=False, installed=False):
    machine = machine_for(image)
    machine.mem_map(FRAME, 0xC0000)
    if factory:
        machine.mem_map(0x20008000, 0x1000)
    if callback is not None:
        machine.mem_map(ROUNDER, 0x1000)
        machine.mem_write(ROUNDER, callback)
        put_word(machine, DRIVER + 0x18, ROUNDER | 1)
    machine.mem_write(DRIVER, struct.pack("<2h", WIDTH, HEIGHT))
    if installed:
        machine.mem_write(DRIVER + 0x10, b"\x08")
        machine.reg_write(UC_ARM_REG_R4, DRIVER - 0x1C)
        run(machine, 0x5520C, 0x5521E)
        address = word(machine, DRIVER + 0x18)
        assert IMAGE_BASE <= (address & ~1) < IMAGE_BASE + len(image) and address & 1
        assert bytes(machine.mem_read(DRIVER + 0x10, 1)) == b"\x2d"
    else:
        machine.mem_write(DRIVER + 0x10, b"\x2d")
    put_word(machine, DISPLAY, DRIVER)
    put_word(machine, DISPLAY + 0x158, 1)
    put_word(machine, DISPLAY_POINTER, DISPLAY)
    put_word(machine, DRIVER + 0x60, DRAW_CONTEXT)
    put_word(machine, DRIVER + 0x0C, DRAW_BUF)
    put_word(machine, DRAW_BUF + 8, FRAME)
    return machine


def area(machine, address):
    return struct.unpack("<4h", machine.mem_read(address, 8))


def count(machine):
    return struct.unpack("<H", machine.mem_read(DISPLAY + 0x154, 2))[0]


def invalidate(machine, coords, factory=False):
    machine.reg_write(UC_ARM_REG_R0, DISPLAY)
    machine.reg_write(UC_ARM_REG_R1, DAMAGE if coords is not None else 0)
    machine.reg_write(UC_ARM_REG_SP, STACK)
    entry = 0x19CF8 if factory else 0x206F8
    return_pc = IMAGE_BASE + entry - 2
    machine.reg_write(UC_ARM_REG_LR, return_pc | 1)
    if coords is not None:
        machine.mem_write(DAMAGE, struct.pack("<4h", *coords))
    machine.emu_start((IMAGE_BASE + entry) | 1, return_pc, count=1_000)
    assert machine.reg_read(UC_ARM_REG_PC) == return_pc


def select_clip(machine, factory=False, full_refresh=False):
    put_word(machine, STACK + 4, 0)
    put_word(machine, STACK + 0x14, 0)
    machine.reg_write(UC_ARM_REG_R5, DISPLAY)
    machine.reg_write(UC_ARM_REG_R7, STACK)
    machine.reg_write(UC_ARM_REG_R10, DISPLAY_POINTER)
    machine.reg_write(UC_ARM_REG_SP, STACK)
    if factory:
        put_word(machine, STACK + 0x10, 0)
        put_word(machine, STACK + 0x14, 0)
        machine.reg_write(UC_ARM_REG_R4, DISPLAY_POINTER)
        run(machine, 0x1A0C4, 0x1A158)
    else:
        run(machine, 0x209D6, 0x20C70 if full_refresh else 0x20CCA)
    assert area(machine, word(machine, DRAW_CONTEXT + 8)) == FULL
    assert word(machine, DRAW_CONTEXT + 4) == word(machine, DRAW_BUF + 8)
    return area(machine, word(machine, DRAW_CONTEXT + 0xC))


def synthetic_redraw(machine, clip, logical):
    x1, y1, x2, y2 = clip
    frame = word(machine, DRAW_CONTEXT + 4)
    for y in range(y1, y2 + 1):
        start = (y * WIDTH + x1) * 4
        stop = (y * WIDTH + x2 + 1) * 4
        machine.mem_write(frame + start, logical[start:stop])


def reversed_frame(machine, factory=False):
    machine.reg_write(UC_ARM_REG_R7, STACK)
    machine.reg_write(UC_ARM_REG_SP, STACK)
    if factory:
        machine.reg_write(UC_ARM_REG_R0, DISPLAY)
        machine.reg_write(UC_ARM_REG_R3, DRIVER)
        machine.reg_write(UC_ARM_REG_R5, DRAW_CONTEXT)
        start, stop = 0x191D6, 0x190C0
    else:
        machine.reg_write(UC_ARM_REG_R0, DRIVER)
        machine.reg_write(UC_ARM_REG_R4, DRAW_CONTEXT)
        machine.reg_write(UC_ARM_REG_R5, DISPLAY)
        start, stop = 0x1F8EC, 0x1FDE2
    machine.emu_start((IMAGE_BASE + start) | 1, IMAGE_BASE + stop, count=2_000_000)
    assert machine.reg_read(UC_ARM_REG_PC) == IMAGE_BASE + stop
    assert machine.reg_read(UC_ARM_REG_R2) == FRAME
    assert area(machine, machine.reg_read(UC_ARM_REG_R1)) == FULL
    return bytes(machine.mem_read(FRAME, PIXELS * 4))


def replay(image, callback, factory=False, installed=False):
    machine = configured_machine(image, callback, factory, installed)
    assert count(machine) == 0
    invalidate(machine, (-10, -10, -2, -1), factory)
    assert count(machine) == 0
    invalidate(machine, FULL, factory)
    assert count(machine) == 1
    pixels = list(range(PIXELS))
    synthetic_redraw(machine, select_clip(machine, factory), struct.pack(f"<{PIXELS}I", *pixels))
    assert reversed_frame(machine, factory) == struct.pack(f"<{PIXELS}I", *reversed(pixels))
    invalidate(machine, None, factory)
    assert count(machine) == 0
    invalidate(machine, SAMPLE, factory)
    invalidate(machine, (21, 22, 24, 25), factory)
    full_invalidation = callback is not None or installed
    expected_areas = 1 if full_invalidation else 2
    assert count(machine) == expected_areas
    selected = select_clip(machine, factory)
    assert selected == (FULL if full_invalidation else SAMPLE)
    pixels[9 * WIDTH + 7] = 0xABCDEF
    synthetic_redraw(machine, selected, struct.pack(f"<{PIXELS}I", *pixels))
    actual = reversed_frame(machine, factory)
    wanted = struct.pack(f"<{PIXELS}I", *reversed(pixels))
    wrong = sum(actual[i:i + 4] != wanted[i:i + 4] for i in range(0, PIXELS * 4, 4))
    assert wrong == (0 if full_invalidation else 175475), wrong
    return {"dirty_rectangles_queued": expected_areas, "second_frame_clip": selected,
            "second_frame_wrong_pixels": wrong}


def main():
    ap, digest = load_ap(V5_NAME)
    factory, _ = load_ap(V5_NAME, "/data/ota/app/vela_factory.bin")
    callback = build_symbols((SYMBOL,))[SYMBOL]
    machine = configured_machine(ap, callback)
    machine.mem_write(DRIVER + 0x10, b"\x09")
    invalidate(machine, SAMPLE)
    assert area(machine, DISPLAY + 0x34) == SAMPLE
    print(json.dumps({
        "scope": "stock AP and factory invalidation, clip and flush; drawing and panel simulated",
        "v5_sha256": digest, "resolution": [WIDTH, HEIGHT],
        "v5_baseline": replay(ap, None),
        "full_frame_rounder": replay(ap, callback),
        "factory_forced_v5_flags_without_rounder": replay(factory, None, factory=True),
        "factory_full_frame_rounder": replay(factory, callback, factory=True),
        "unrotated_invalidation_preserved": True,
    }, indent=2))


if __name__ == "__main__":
    main()
