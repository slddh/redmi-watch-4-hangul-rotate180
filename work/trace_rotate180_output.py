"""Run firmware instructions to inspect framebuffer submission and buffer changes."""

import json
import struct

from check_rotate180_framebuffer import IMAGE_BASE, load_ap, V5_NAME
from check_rotate180_present32 import (
    build as build_rotation, present, CODE as ROTATION_CODE, FRAME_SPACE,
    SOURCE, OUTPUT_A,
)
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
    UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_SP,
)

RAM = 0x20000000
STATE = RAM + 0x100
STACK = RAM + 0x800
FRAME0, FRAME1 = 0x21000000, 0x21100000
LCDC_BASE = 0x40200000
MMIO_TABLE = 0x3C14B3BC
DEVICE_FD = 9
PLANE_YOFFSET = 460
DIRTY = (8, 21, 20, 29)  # inclusive LVGL rectangle
UPDATE, PAN = 0x2807, 0x2816
NORMAL_FBDEV = (0x54F92, 0x55026, 0x64624, UC_ARM_REG_R5)
FACTORY_FBDEV = (0x3E17E, 0x3E142, 0x45584, UC_ARM_REG_R4)


def machine_for(image):
    machine = Uc(UC_ARCH_ARM, UC_MODE_MCLASS | UC_MODE_THUMB)
    machine.mem_map(IMAGE_BASE, (len(image) + 0xFFF) & ~0xFFF)
    machine.mem_write(IMAGE_BASE, image)
    machine.mem_map(RAM, 0x1000)
    machine.reg_write(UC_ARM_REG_R7, STACK)
    machine.reg_write(UC_ARM_REG_SP, STACK)
    return machine


def run(machine, start, stop):
    machine.emu_start((IMAGE_BASE + start) | 1, IMAGE_BASE + stop, count=1_000)
    assert machine.reg_read(UC_ARM_REG_PC) == IMAGE_BASE + stop


def put_word(machine, addr, val):
    machine.mem_write(addr, struct.pack("<I", val))


def word(machine, addr):
    return struct.unpack("<I", machine.mem_read(addr, 4))[0]


def intercept_ioctl(machine, address, backend=None):
    events = []

    def record(uc, *_):
        fd, request, argument = [uc.reg_read(reg) for reg in (
            UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
        )]
        assert fd == DEVICE_FD
        if request == UPDATE:
            event = [request, *struct.unpack("<4H", uc.mem_read(argument, 8))]
        elif request == PAN:
            event = [request, word(uc, argument + 0x18)]
        else:
            raise AssertionError(f"Unexpected ioctl {request:#x}")
        events.append(event)
        result = 0 if backend is None else backend(uc, request, argument, event)
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    machine.hook_add(UC_HOOK_CODE, record, begin=address, end=address)
    return events


def initialize_fbdev(machine, state=STATE):
    for offset, value in {
        0x98: FRAME0, 0x1A8: DEVICE_FD, 0x1AC: FRAME0,
        0x1B0: FRAME1, 0x1B4: PLANE_YOFFSET, 0x1DC: 1,
    }.items():
        put_word(machine, state + offset, value)
    machine.mem_write(state + 0x19E, struct.pack("<4H", *DIRTY))


def check_lvgl_update(image, offsets):
    start, stop, ioctl_address, state_register = offsets
    machine = machine_for(image)
    events = intercept_ioctl(machine, IMAGE_BASE + ioctl_address)
    machine.reg_write(state_register, STATE)
    initialize_fbdev(machine)
    run(machine, start, stop)
    assert word(machine, STATE + 0x94) == FRAME0
    assert word(machine, STATE + 0x98) == FRAME1
    run(machine, start, stop)
    assert word(machine, STATE + 0x94) == FRAME1
    assert word(machine, STATE + 0x98) == FRAME0
    assert events == [
        [UPDATE, 8, 21, 13, 9], [PAN, 0],
        [UPDATE, 8, 21 + PLANE_YOFFSET, 13, 9], [PAN, PLANE_YOFFSET],
    ], events
    return events


def check_startup_animation(image):
    machine = machine_for(image)
    events = intercept_ioctl(machine, IMAGE_BASE + 0x4B9170)
    machine.reg_write(UC_ARM_REG_R4, STATE)
    display_info = RAM + 0x300
    put_word(machine, STATE, display_info)
    put_word(machine, display_info, DEVICE_FD)
    put_word(machine, display_info + 0x28, PLANE_YOFFSET)
    run(machine, 0x25AC8A, 0x25ACA2)
    assert events == [[PAN, 0]], events
    return events


def board_machine(image):
    machine = machine_for(image)
    machine.mem_map(MMIO_TABLE & ~0xFFF, 0x1000)
    machine.mem_map(LCDC_BASE, 0x1000)
    table_offset = MMIO_TABLE - 0x3BFF1C2C
    machine.mem_write(MMIO_TABLE, image[table_offset:table_offset + 12])
    register = word(machine, MMIO_TABLE)
    assert register == LCDC_BASE + 0xF4
    machine.reg_write(UC_ARM_REG_R4, STATE)
    put_word(machine, STATE + 0x54, FRAME0)
    put_word(machine, STATE + 0x5C, 1170)
    put_word(machine, STATE + 0xD4, 0x42)
    return machine, register


def check_board_controller(image):
    machine, register = board_machine(image)
    case_results = []
    for row_offset in (0, 13):
        put_word(machine, STACK + 0x18, row_offset)
        put_word(machine, LCDC_BASE + 0x224, 0x80)
        run(machine, 0x4F0BAE, 0x4F0BCE)
        frame_address = word(machine, register)
        assert frame_address == FRAME0 + (row_offset * 1170 + 16 if row_offset else 0)
        assert word(machine, STATE + 0x6C) == 0x42
        assert word(machine, LCDC_BASE + 0x224) == 0x81
        case_results.append({
            "row_offset": row_offset,
            "frame_address": f"{frame_address:#x}",
            "controller_start_bit_set": True,
        })
    return case_results


def check_rotated_board_output(image, rotation24):
    machine, register = board_machine(image)
    machine.mem_map(RAM + 0x1000, 0x1000)
    machine.mem_map(ROTATION_CODE, 0x1000)
    machine.mem_write(ROTATION_CODE, rotation24)
    for address in (SOURCE, OUTPUT_A):
        machine.mem_map(address, FRAME_SPACE)

    width, height = 390, 450
    size = width * height
    original = b"".join(struct.pack("<I", i * 19 + 0x832034)[:3] for i in range(size))
    machine.mem_write(SOURCE, original)
    assert present(machine, (SOURCE, width, size), (OUTPUT_A, width, size), width, height) == 1
    expected = b"".join(original[i:i + 3] for i in range(len(original) - 3, -1, -3))

    # The integration shim supplies the staging address before the original
    # board instructions take the full-frame path. No firmware bytes change.
    put_word(machine, STATE + 0x54, OUTPUT_A)
    put_word(machine, STACK + 0x18, 0)
    machine.reg_write(UC_ARM_REG_R4, STATE)
    machine.reg_write(UC_ARM_REG_SP, STACK)
    run(machine, 0x4F0BAE, 0x4F0BCE)
    assert word(machine, register) == OUTPUT_A
    assert word(machine, LCDC_BASE + 0x224) & 1
    assert machine.mem_read(word(machine, register), len(original)) == expected
    assert machine.mem_read(SOURCE, len(original)) == original
    return {
        "size": [width, height], "bits_per_pixel": 24,
        "rotated_staging_address_written": True,
        "all_pixels_match": True, "source_unchanged": True,
        "row_offset": 0,
    }


def check_controller_status(image, factory):
    if factory:
        entry = 0x265A9C
        calls = (0x270770, 0xEA2A4)
        state_address = 0x3C0C0EC4
        outcomes = {0x265B5A: "decrements_pending", 0x265B10: "other_irq",
                    0x265B80: "ignored"}
    else:
        entry = 0x4F09C6
        calls = (0x4FAE84, 0x1E406C)
        state_address = 0x3C1B8B78
        outcomes = {0x4F0A88: "decrements_pending", 0x4F0A40: "other_irq",
                    0x4F0AB2: "ignored"}

    machine = machine_for(image)
    for addr in {LCDC_BASE, state_address & ~0xFFF, 0x3C1E5000}:
        machine.mem_map(addr, 0x1000)

    def return_zero(uc, *_):
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def exit_before_subsequent_handlers(uc, *_):
        uc.emu_stop()

    for offset in calls:
        machine.hook_add(UC_HOOK_CODE, return_zero, begin=IMAGE_BASE + offset, end=IMAGE_BASE + offset)
    for offset in outcomes:
        machine.hook_add(
            UC_HOOK_CODE, exit_before_subsequent_handlers,
            begin=IMAGE_BASE + offset, end=IMAGE_BASE + offset,
        )

    results = []
    for status, expected in (
        (0, "ignored"), (1 << 27, "ignored"), (1 << 21, "other_irq"),
        ((1 << 21) | (1 << 27), "decrements_pending"),
    ):
        put_word(machine, LCDC_BASE + 0x1C4, status)
        put_word(machine, state_address + 0xE0, 0)
        put_word(machine, state_address + 0xE4, 1)
        put_word(machine, state_address + 0xF0, 2)
        machine.emu_start((IMAGE_BASE + entry) | 1, 0, count=500)
        result = outcomes[machine.reg_read(UC_ARM_REG_PC) - IMAGE_BASE]
        assert result == expected, (factory, hex(status), result)
        pending = word(machine, state_address + 0xF0)
        assert pending == (1 if expected == "decrements_pending" else 2)
        results.append({"status": f"{status:#010x}", "branch": result, "pending": pending})
    return results


def main():
    ap, digest = load_ap(V5_NAME)
    factory, _ = load_ap(V5_NAME, "/data/ota/app/vela_factory.bin")
    print(json.dumps({
        "package_sha256": digest,
        "normal_fbdev": check_lvgl_update(ap, NORMAL_FBDEV),
        "factory_fbdev": check_lvgl_update(factory, FACTORY_FBDEV),
        "startup_animation": check_startup_animation(ap),
        "early_board_output": check_board_controller(ap),
        "early_board_output_with_rotation_shim": check_rotated_board_output(ap, build_rotation()[24]),
        "normal_controller_status": check_controller_status(ap, factory=False),
        "factory_controller_status": check_controller_status(factory, factory=True),
        "scope": "firmware request preparation with synthetic driver state and stubbed ioctl/MMIO",
    }, indent=2))


if __name__ == "__main__":
    main()
