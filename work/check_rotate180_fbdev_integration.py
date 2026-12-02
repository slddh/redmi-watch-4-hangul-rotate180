"""Exercise the rotation adapter with the AP and factory submission instructions."""

import json
import struct

from check_rotate180_framebuffer import IMAGE_BASE, load_ap, V5_NAME
from check_rotate180_present32 import (
    build_symbols, CODE as ADAPTER, FRAME_SPACE, OUTPUT_A, OUTPUT_B, RETURN,
)
from trace_rotate180_output import (
    FACTORY_FBDEV, FRAME0, FRAME1, NORMAL_FBDEV, PAN, PLANE_YOFFSET, RAM,
    STACK, STATE, UPDATE, initialize_fbdev, intercept_ioctl, machine_for,
    run, word,
)
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1,
    UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R7, UC_ARM_REG_SP,
)

WIDTH, HEIGHT = 390, 450
DRAW_STRIDE, OUT_STRIDE = 392, 396
PAD = b"\x77\xaa\x55\xcc"
SLOTS = (RAM + 0x360, RAM + 0x380)
VIEW = RAM + 0x3B0
REQUEST = RAM + 0x3C0
PREPARE = "rotate180_prepare_scanout32"
RELEASE = "rotate180_release_scanout"


def adapter_call(machine, offset, *args):
    call_stack = RAM + 0x1FF0
    for reg, arg in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
        machine.reg_write(reg, arg)
    if len(args) > 4:
        machine.mem_write(call_stack, struct.pack("<I", args[4]))
    machine.reg_write(UC_ARM_REG_SP, call_stack)
    machine.reg_write(UC_ARM_REG_LR, RETURN | 1)
    machine.emu_start((ADAPTER + offset) | 1, RETURN, count=3_000_000)
    assert machine.reg_read(UC_ARM_REG_PC) == RETURN
    return machine.reg_read(UC_ARM_REG_R0)


def original_frame():
    return bytearray(b"".join(
        b"".join(struct.pack("<I", y * WIDTH + x + 0x12340000) for x in range(WIDTH)) +
        PAD * (DRAW_STRIDE - WIDTH)
        for y in range(HEIGHT)
    ))


def expected_frame(logical):
    return b"".join(
        b"".join(logical[row + x * 4:row + x * 4 + 4] for x in range(WIDTH - 1, -1, -1)) +
        PAD * (OUT_STRIDE - WIDTH)
        for row in range((HEIGHT - 1) * DRAW_STRIDE * 4, -1, -DRAW_STRIDE * 4)
    )


def check_backend(image, offsets, adapter):
    start, stop, ioctl, state_register = offsets
    machine = machine_for(image)
    machine.mem_map(RAM + 0x1000, 0x1000)
    machine.mem_map(ADAPTER, 0x1000)
    assert len(adapter[PREPARE]) < 0x400 and len(adapter[RELEASE]) < 0x100
    machine.mem_write(ADAPTER, adapter[PREPARE])
    machine.mem_write(ADAPTER + 0x400, adapter[RELEASE])
    for address in (FRAME0, FRAME1, OUTPUT_A, OUTPUT_B):
        machine.mem_map(address, FRAME_SPACE)
    initialize_fbdev(machine)
    for slot, dest, y in zip(SLOTS, (OUTPUT_A, OUTPUT_B), (0, PLANE_YOFFSET)):
        machine.mem_write(slot, struct.pack("<6I", dest, OUT_STRIDE, OUT_STRIDE * HEIGHT, y, 0, 0))
        machine.mem_write(dest, PAD * (OUT_STRIDE * HEIGHT))

    submitted = []
    prepared = None

    def display(uc, op, argument, original_event):
        assert prepared is not None
        bank, y, _, output_rect = prepared
        logical_address = (FRAME0, FRAME1)[bank]
        if op == UPDATE:
            assert word(uc, STATE + 0x98) == logical_address
            assert original_event == [UPDATE, 8, y + 21, 13, 9]
            # Test glue routes the real callback's request to the adapter's
            # physical update. This callback is a model of the lower driver.
            uc.mem_write(argument, struct.pack("<4H", *output_rect))
            submitted.append([op, *struct.unpack("<4H", uc.mem_read(argument, 8))])
        elif op == PAN:
            assert word(uc, STATE + 0x94) == logical_address
            assert original_event == [PAN, y]
            submitted.append([op, y])
        return 0

    intercept_ioctl(machine, IMAGE_BASE + ioctl, display)
    logical = original_frame()

    def set_source(bank, frame):
        address = (FRAME0, FRAME1)[bank]
        machine.mem_write(address, bytes(frame))
        machine.mem_write(VIEW, struct.pack("<3I", address, DRAW_STRIDE, DRAW_STRIDE * HEIGHT))

    def prepare(bank):
        return adapter_call(machine, 0, SLOTS[bank], VIEW, WIDTH, HEIGHT, REQUEST)

    def send(bank, frame):
        nonlocal prepared
        set_source(bank, frame)
        assert prepare(bank) == 1
        x, y, width, height, ticket = struct.unpack("<4HI", machine.mem_read(REQUEST, 12))
        expected_base = (0, PLANE_YOFFSET)[bank]
        assert (x, y, width, height) == (0, expected_base, WIDTH, HEIGHT)
        prepared = (bank, y, ticket, (x, y, width, height))
        machine.reg_write(state_register, STATE)
        machine.reg_write(UC_ARM_REG_R7, STACK)
        machine.reg_write(UC_ARM_REG_SP, STACK)
        run(machine, start, stop)
        expected = expected_frame(frame)
        assert machine.mem_read((OUTPUT_A, OUTPUT_B)[bank], len(expected)) == expected
        assert machine.mem_read((FRAME0, FRAME1)[bank], len(frame)) == frame
        return ticket, expected

    first, prior_output = send(0, logical)
    logical[0] ^= 0xBE
    second, second_output = send(1, logical)
    logical[12] ^= 0x79
    set_source(0, logical)
    assert prepare(0) == 0
    assert machine.mem_read(OUTPUT_A, len(prior_output)) == prior_output
    assert len(submitted) == 4
    assert adapter_call(machine, 0x400, SLOTS[0], first + 1) == 0
    assert adapter_call(machine, 0x400, SLOTS[0], first) == 1
    third, _ = send(0, logical)
    assert third != first
    assert adapter_call(machine, 0x400, SLOTS[0], first) == 0
    assert word(machine, SLOTS[0] + 20) == third
    assert machine.mem_read(OUTPUT_B, len(second_output)) == second_output
    assert adapter_call(machine, 0x400, SLOTS[0], third) == 1
    assert adapter_call(machine, 0x400, SLOTS[1], second) == 1
    assert word(machine, SLOTS[0] + 20) == word(machine, SLOTS[1] + 20) == 0
    assert submitted == [
        [UPDATE, 0, 0, WIDTH, HEIGHT], [PAN, 0],
        [UPDATE, 0, PLANE_YOFFSET, WIDTH, HEIGHT], [PAN, PLANE_YOFFSET],
        [UPDATE, 0, 0, WIDTH, HEIGHT], [PAN, 0],
    ], submitted
    return {
        "output_pixels_matched": 3 * WIDTH * HEIGHT,
        "logical_frame_preserved": True,
        "reuse_before_release_rejected": True,
        "stale_completion_rejected": True,
        "physical_driver_requests": submitted,
    }


def main():
    ap, digest = load_ap(V5_NAME)
    factory, _ = load_ap(V5_NAME, "/data/ota/app/vela_factory.bin")
    adapter = build_symbols((PREPARE, RELEASE))
    print(json.dumps({
        "scope": "original AP and factory callbacks with test-only staging, ioctl and completion",
        "firmware_sha256": digest,
        "normal_system": check_backend(ap, NORMAL_FBDEV, adapter),
        "factory_system": check_backend(factory, FACTORY_FBDEV, adapter),
    }, indent=2))


if __name__ == "__main__":
    main()
