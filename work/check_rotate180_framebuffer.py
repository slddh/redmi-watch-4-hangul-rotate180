"""Run the v5 AP rotation instructions on synthetic pixels and touch points."""

import csv
import hashlib
import io
import json
import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "work" / "analysis_deps"))

from unicorn import UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import (
    UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R2, UC_ARM_REG_R4,
    UC_ARM_REG_R5, UC_ARM_REG_R7,
)

IMAGE_BASE = 0x0C100000
DATA_BASE = 0x20000000
FRAME = DATA_BASE + 0x100
AREA = DATA_BASE + 0x200
DRIVER = DATA_BASE + 0x300
DISPLAY = DATA_BASE + 0x400
DRAW_CONTEXT = DATA_BASE + 0x500
STACK = DATA_BASE + 0x600
INPUT_DRIVER = DATA_BASE + 0x700
INPUT_DEVICE = DATA_BASE + 0x800
WIDTH, HEIGHT = 4, 3
ORIENTATION_MASK = 0x34
V4_NAME = "n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED"
V5_NAME = "n65_1.6.161_hangul_v5_rotate180.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED"


def load_ap(filename, member="/data/ota/app/vela_ap.bin"):
    path = ROOT / "outputs" / "韩文离线候选" / filename
    candidate = path.read_bytes()
    with (ROOT / "outputs" / "container_entries.csv").open(encoding="utf-8-sig") as table:
        row = next(r for r in csv.DictReader(table) if r["name"] == member)
    offset, size = struct.unpack_from("<II", candidate, int(row["entry_offset"]) + 4)
    start = 447640 + offset
    with zipfile.ZipFile(io.BytesIO(candidate[start:start + size])) as archive:
        image = archive.read(archive.infolist()[0])
    return image, hashlib.sha256(candidate).hexdigest()


def make_machine(code, width=WIDTH, height=HEIGHT):
    machine = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    machine.mem_map(IMAGE_BASE, (len(code) + 0xFFF) & ~0xFFF)
    machine.mem_write(IMAGE_BASE, code)
    machine.mem_map(DATA_BASE, 0x1000)
    machine.mem_write(DRIVER, struct.pack("<hhhhhh", width, height, -1, -1, 0, 0))
    machine.mem_write(DISPLAY, struct.pack("<I", DRIVER))
    machine.reg_write(UC_ARM_REG_R7, STACK)
    return machine


def configure_display(code):
    machine = make_machine(code)
    machine.reg_write(UC_ARM_REG_R4, DRIVER)
    machine.emu_start((IMAGE_BASE + 0x426A8) | 1, IMAGE_BASE + 0x426C4, count=20)
    assert machine.reg_read(UC_ARM_REG_PC) == IMAGE_BASE + 0x426C4
    default_flag_byte = machine.mem_read(DRIVER + 0x10, 1)[0]
    machine.reg_write(UC_ARM_REG_R4, DRIVER - 0x1C)
    machine.emu_start((IMAGE_BASE + 0x5520C) | 1, IMAGE_BASE + 0x5521E, count=10)
    assert machine.reg_read(UC_ARM_REG_PC) == IMAGE_BASE + 0x5521E
    return default_flag_byte, machine.mem_read(DRIVER + 0x10, 1)[0]


def flush(code, flag_byte, pixels):
    machine = make_machine(code)
    machine.mem_write(DRIVER + 0x10, bytes([flag_byte]))
    machine.mem_write(FRAME, struct.pack("<12I", *pixels))
    machine.mem_write(AREA, struct.pack("<4h", 0, 0, WIDTH - 1, HEIGHT - 1))
    machine.mem_write(DRAW_CONTEXT + 4, struct.pack("<II", FRAME, AREA))
    machine.reg_write(UC_ARM_REG_R0, DRIVER)
    machine.reg_write(UC_ARM_REG_R4, DRAW_CONTEXT)
    machine.reg_write(UC_ARM_REG_R5, DISPLAY)
    # Execute through the orientation branch, then stop before the actual panel callback.
    stop = 0x1F92E if not flag_byte & ORIENTATION_MASK else 0x1FDE2
    machine.emu_start((IMAGE_BASE + 0x1F8EC) | 1, IMAGE_BASE + stop, count=1500)
    assert machine.reg_read(UC_ARM_REG_PC) == IMAGE_BASE + stop
    assert machine.reg_read(UC_ARM_REG_R2) == FRAME
    assert struct.unpack("<4h", machine.mem_read(STACK + 0x58, 8)) == (0, 0, WIDTH - 1, HEIGHT - 1)
    return list(struct.unpack("<12I", machine.mem_read(FRAME, 48)))


def touch(code, flag_byte, point, width=WIDTH, height=HEIGHT):
    machine = make_machine(code, width, height)
    machine.mem_write(DRIVER + 0x10, bytes([flag_byte]))
    machine.mem_write(INPUT_DRIVER + 0x10, struct.pack("<I", DISPLAY))
    machine.mem_write(STACK + 8, struct.pack("<2h", *point))
    machine.reg_write(UC_ARM_REG_R2, INPUT_DRIVER)
    machine.reg_write(UC_ARM_REG_R4, INPUT_DEVICE)
    machine.emu_start((IMAGE_BASE + 0x15348) | 1, IMAGE_BASE + 0x1536A, count=100)
    assert machine.reg_read(UC_ARM_REG_PC) == IMAGE_BASE + 0x1536A
    return tuple(struct.unpack("<2h", machine.mem_read(STACK + 8, 4)))


def main():
    v4_code, _ = load_ap(V4_NAME)
    code, digest = load_ap(V5_NAME)
    assert code[0x426A8:0x426AC] == bytes.fromhex("44 f2 2c 10")
    v4_default, v4_flags = configure_display(v4_code)
    v5_default, v5_flags = configure_display(code)
    assert (v4_default, v4_flags, v5_default, v5_flags) == (0x08, 0x09, 0x2C, 0x2D)
    first_scene = list(range(WIDTH * HEIGHT))
    first_result = flush(code, v5_flags, first_scene)
    assert first_result == first_scene[::-1]
    second_scene = first_scene.copy()
    second_scene[0] = 100
    v5_partial = first_result.copy()
    v5_partial[0] = 100
    actual = flush(code, v5_flags, v5_partial)
    expected = second_scene[::-1]
    assert actual != expected
    assert flush(v4_code, v4_flags, second_scene) == second_scene
    assert flush(code, v5_flags, second_scene) == expected
    points = [(x, y) for y in range(HEIGHT) for x in range(WIDTH)]
    assert all(touch(v4_code, v4_flags, point) == point for point in points)
    assert all(touch(code, v5_flags, point) == (WIDTH - 1 - point[0], HEIGHT - 1 - point[1])
               for point in points)
    print(json.dumps({
        "v5_sha256": digest,
        "v4_flags_default_and_after_fbdev_init": [v4_default, v4_flags],
        "v5_flags_default_and_after_fbdev_init": [v5_default, v5_flags],
        "frame_size": [WIDTH, HEIGHT],
        "first_v5_flush": first_result,
        "second_v5_flush_after_partial_redraw": actual,
        "expected_second_flush": expected,
        "differing_pixels": sum(a != b for a, b in zip(actual, expected)),
        "touch_points_checked_per_orientation": len(points),
        "controls": ["unrotated refresh", "rotated refresh with full buffer redrawn"],
        "scope": "AP instructions up to the display callback, with synthetic input and buffer reuse",
    }, indent=2))


if __name__ == "__main__":
    main()
