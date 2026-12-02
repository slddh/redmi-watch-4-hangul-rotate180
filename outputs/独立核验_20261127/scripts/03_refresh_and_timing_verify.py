# -*- coding: utf-8 -*-
"""步骤 3：复现旧 v5 局部刷新错帧，压力验证 180° 刷新修复并核查时序与性能影响。"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_audit import (  # noqa: E402
    AP_IMAGE_BASE,
    AP_PATH,
    PACKAGES,
    REPORTS_DIR,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    ensure_dirs,
    find_single_entry_bytes,
    parse_container_from_bytes,
    sha256_bytes,
    write_json,
)

from capstone import CS_ARCH_ARM, CS_MODE_MCLASS, CS_MODE_THUMB, Cs  # noqa: E402
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc  # noqa: E402
from unicorn.arm_const import (  # noqa: E402
    UC_ARM_REG_FP,
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R7,
    UC_ARM_REG_R10,
    UC_ARM_REG_SP,
)

PIXELS = SCREEN_WIDTH * SCREEN_HEIGHT  # 390 * 450 = 175,500
FULL_AREA = (0, 0, SCREEN_WIDTH - 1, SCREEN_HEIGHT - 1)
PLANE_YOFFSET = 460
DEVICE_FD = 9
IOCTL_UPDATE = 0x2807
IOCTL_PAN = 0x2816

# 仿真内存布局（与原厂固件分离，互不干扰）
RAM_BASE = 0x20000000
DISPLAY_ADDR = RAM_BASE + 0x100
DRIVER_ADDR = RAM_BASE + 0x2C0
DRAW_CONTEXT_ADDR = RAM_BASE + 0x340
DRAW_BUF_ADDR = RAM_BASE + 0x380
DISPLAY_PTR_ADDR = RAM_BASE + 0x3A0
DAMAGE_ADDR = RAM_BASE + 0x3C0
FBDEV_STATE_ADDR = RAM_BASE + 0x500
STACK_ADDR = RAM_BASE + 0x900
FRAME0_ADDR = 0x21000000
FRAME1_ADDR = 0x21100000

# 原厂 AP 中与显示刷新、驱动初始化相关的真实文件偏移
OFF_DRV_FLAGS_DEFAULT = 0x426A8
OFF_FBDEV_INIT_FLAGS = 0x5520C
OFF_FBDEV_INIT_END = 0x5521E
OFF_FBDEV_FLUSH = 0x54EF4
OFF_FBDEV_IOCTL_CALL = 0x64624
OFF_LV_DISP_FLUSH_READY = 0x42AA8
OFF_INVALIDATE_AREA = 0x206F8
OFF_SELECT_CLIP_START = 0x209D6
OFF_SELECT_CLIP_FULL_STOP = 0x20C70
OFF_SELECT_CLIP_PARTIAL_STOP = 0x20CCA
OFF_CALL_FLUSH_ENTRY = 0x1F8C0
OFF_CALL_FLUSH_SW_ROT_ENTRY = 0x1F8EC
OFF_CALL_FLUSH_END = 0x1F958
OFF_CALL_FLUSH_V5_SW_ROT_STOP = 0x1FDE2
OFF_PATCH_WRAPPER = 0x25AC20


def put_u32(uc: Uc, addr: int, val: int) -> None:
    uc.mem_write(addr, struct.pack("<I", val & 0xFFFFFFFF))


def get_u32(uc: Uc, addr: int) -> int:
    return struct.unpack("<I", uc.mem_read(addr, 4))[0]


def make_ap_machine(ap_bytes: bytes, double_buffer: bool = True, init_driver: bool = True) -> Uc:
    """映射 AP 二进制与模拟 RAM，并可选执行固件自身的显示驱动标志初始化指令。"""
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.mem_map(AP_IMAGE_BASE, (len(ap_bytes) + 0xFFF) & ~0xFFF)
    uc.mem_write(AP_IMAGE_BASE, ap_bytes)
    uc.mem_map(RAM_BASE, 0x2000)
    uc.mem_map(FRAME0_ADDR, 0xC0000)
    uc.mem_map(FRAME1_ADDR, 0xC0000)

    # 先执行 0x426A8 默认驱动字段初始化（会写入默认 320x240），再写入屏幕真实分辨率 390x450 并执行 0x5520C fbdev_init 标志改写
    uc.reg_write(UC_ARM_REG_SP, STACK_ADDR)
    uc.reg_write(UC_ARM_REG_R7, STACK_ADDR)
    if init_driver:
        uc.reg_write(UC_ARM_REG_R4, DRIVER_ADDR)
        uc.emu_start((AP_IMAGE_BASE + OFF_DRV_FLAGS_DEFAULT) | 1, AP_IMAGE_BASE + 0x426C4, count=100)
        assert uc.reg_read(UC_ARM_REG_PC) == AP_IMAGE_BASE + 0x426C4
        uc.mem_write(DRIVER_ADDR, struct.pack("<2h", SCREEN_WIDTH, SCREEN_HEIGHT))

        uc.reg_write(UC_ARM_REG_R4, DRIVER_ADDR - 0x1C)
        uc.emu_start((AP_IMAGE_BASE + OFF_FBDEV_INIT_FLAGS) | 1, AP_IMAGE_BASE + OFF_FBDEV_INIT_END, count=100)
        assert uc.reg_read(UC_ARM_REG_PC) == AP_IMAGE_BASE + OFF_FBDEV_INIT_END
    else:
        uc.mem_write(DRIVER_ADDR, struct.pack("<2h", SCREEN_WIDTH, SCREEN_HEIGHT))

    put_u32(uc, DRIVER_ADDR + 0x14, (AP_IMAGE_BASE + OFF_FBDEV_FLUSH) | 1)
    put_u32(uc, DRIVER_ADDR + 0x60, DRAW_CONTEXT_ADDR)
    put_u32(uc, DRIVER_ADDR + 0x0C, DRAW_BUF_ADDR)
    put_u32(uc, DRIVER_ADDR + 0x70, FBDEV_STATE_ADDR)

    put_u32(uc, DISPLAY_ADDR, DRIVER_ADDR)
    put_u32(uc, DISPLAY_ADDR + 0x158, 1)
    put_u32(uc, DISPLAY_PTR_ADDR, DISPLAY_ADDR)

    put_u32(uc, DRAW_BUF_ADDR, FRAME0_ADDR)
    put_u32(uc, DRAW_BUF_ADDR + 4, FRAME1_ADDR if double_buffer else 0)
    put_u32(uc, DRAW_BUF_ADDR + 8, FRAME0_ADDR)
    put_u32(uc, DRAW_BUF_ADDR + 0x0C, PIXELS)

    # fbdev_state 字段初始化
    for off, val in {
        0x90: DISPLAY_ADDR,
        0x98: FRAME0_ADDR,
        0x1A8: DEVICE_FD,
        0x1AC: FRAME0_ADDR,
        0x1B0: FRAME1_ADDR,
        0x1B4: PLANE_YOFFSET,
        0x1DC: 1 if double_buffer else 0,
    }.items():
        put_u32(uc, FBDEV_STATE_ADDR + off, val)

    for frame in (FRAME0_ADDR, FRAME1_ADDR):
        uc.mem_write(frame + PIXELS * 4, b"SENTINEL_END")
    return uc


def read_area(uc: Uc, addr: int) -> tuple[int, int, int, int]:
    return struct.unpack("<4h", uc.mem_read(addr, 8))


def dirty_count(uc: Uc) -> int:
    return struct.unpack("<H", uc.mem_read(DISPLAY_ADDR + 0x154, 2))[0]


def call_invalidate(uc: Uc, area: tuple[int, int, int, int] | None) -> None:
    uc.reg_write(UC_ARM_REG_R0, DISPLAY_ADDR)
    uc.reg_write(UC_ARM_REG_R1, DAMAGE_ADDR if area is not None else 0)
    uc.reg_write(UC_ARM_REG_SP, STACK_ADDR)
    ret_addr = AP_IMAGE_BASE + OFF_INVALIDATE_AREA - 2
    uc.reg_write(UC_ARM_REG_LR, ret_addr | 1)
    if area is not None:
        uc.mem_write(DAMAGE_ADDR, struct.pack("<4h", *area))
    uc.emu_start((AP_IMAGE_BASE + OFF_INVALIDATE_AREA) | 1, ret_addr, count=5000)
    assert uc.reg_read(UC_ARM_REG_PC) == ret_addr


def call_select_clip(uc: Uc, full_refresh: bool) -> tuple[int, int, int, int]:
    put_u32(uc, STACK_ADDR + 4, 0)
    put_u32(uc, STACK_ADDR + 0x14, 0)
    uc.reg_write(UC_ARM_REG_R5, DISPLAY_ADDR)
    uc.reg_write(UC_ARM_REG_R7, STACK_ADDR)
    uc.reg_write(UC_ARM_REG_R10, DISPLAY_PTR_ADDR)
    uc.reg_write(UC_ARM_REG_SP, STACK_ADDR)
    stop = OFF_SELECT_CLIP_FULL_STOP if full_refresh else OFF_SELECT_CLIP_PARTIAL_STOP
    uc.emu_start((AP_IMAGE_BASE + OFF_SELECT_CLIP_START) | 1, AP_IMAGE_BASE + stop, count=5000)
    assert uc.reg_read(UC_ARM_REG_PC) == AP_IMAGE_BASE + stop
    assert get_u32(uc, DRAW_CONTEXT_ADDR + 4) == get_u32(uc, DRAW_BUF_ADDR + 8)
    return read_area(uc, get_u32(uc, DRAW_CONTEXT_ADDR + 0x0C))


def write_synthetic_draw(uc: Uc, clip: tuple[int, int, int, int], logical_bytes: bytes) -> None:
    """测试夹具替代部分：按 LVGL 裁剪区把合成逻辑画面写入当前 draw_buf->buf_act。"""
    x1, y1, x2, y2 = clip
    buf_act = get_u32(uc, DRAW_CONTEXT_ADDR + 4)
    for y in range(y1, y2 + 1):
        row_start = (y * SCREEN_WIDTH + x1) * 4
        row_end = (y * SCREEN_WIDTH + x2 + 1) * 4
        uc.mem_write(buf_act + row_start, logical_bytes[row_start:row_end])


def install_ioctl_hook(uc: Uc, captured_submissions: list[dict] | None = None) -> list[list[int]]:
    """拦截 ioctl(0x2807 FBIO_UPDATE, 0x2816 FBIOPAN_DISPLAY) 并记录提交的缓冲与区域。"""
    events: list[list[int]] = []

    def on_ioctl(emu: Uc, *_args) -> None:
        fd, req, arg = (emu.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        assert fd == DEVICE_FD
        if req == IOCTL_UPDATE:
            rect = struct.unpack("<4H", emu.mem_read(arg, 8))
            events.append([req, *rect])
            if captured_submissions is not None:
                bank = get_u32(emu, FBDEV_STATE_ADDR + 0x98)
                captured_submissions.append(
                    {
                        "bank": bank,
                        "rect": list(rect),
                        "frame_bytes": bytes(emu.mem_read(bank, PIXELS * 4)),
                    }
                )
        elif req == IOCTL_PAN:
            yoff = get_u32(emu, arg + 0x18)
            events.append([req, yoff])
        else:
            raise AssertionError(f"未预期 ioctl: {req:#x}")
        emu.reg_write(UC_ARM_REG_R0, 0)
        emu.reg_write(UC_ARM_REG_PC, emu.reg_read(UC_ARM_REG_LR))

    uc.hook_add(UC_HOOK_CODE, on_ioctl, begin=AP_IMAGE_BASE + OFF_FBDEV_IOCTL_CALL, end=AP_IMAGE_BASE + OFF_FBDEV_IOCTL_CALL)
    return events


def reproduce_v5_corruption(v5_ap: bytes) -> dict:
    """复现旧 v5 在单缓冲复用+局部重绘下的错帧缺陷。"""
    uc = make_ap_machine(v5_ap, double_buffer=False, init_driver=True)
    flags = uc.mem_read(DRIVER_ADDR + 0x10, 1)[0]
    assert flags == 0x2D

    # 第 1 帧：全屏绘制并执行 v5 原地旋转
    logical = list(range(PIXELS))
    logical_bytes = struct.pack(f"<{PIXELS}I", *logical)
    call_invalidate(uc, FULL_AREA)
    clip1 = call_select_clip(uc, full_refresh=False)
    assert clip1 == FULL_AREA
    write_synthetic_draw(uc, clip1, logical_bytes)

    uc.reg_write(UC_ARM_REG_R0, DRIVER_ADDR)
    uc.reg_write(UC_ARM_REG_R4, DRAW_CONTEXT_ADDR)
    uc.reg_write(UC_ARM_REG_R5, DISPLAY_ADDR)
    uc.reg_write(UC_ARM_REG_R7, STACK_ADDR)
    uc.reg_write(UC_ARM_REG_SP, STACK_ADDR)
    uc.emu_start((AP_IMAGE_BASE + OFF_CALL_FLUSH_SW_ROT_ENTRY) | 1, AP_IMAGE_BASE + OFF_CALL_FLUSH_V5_SW_ROT_STOP, count=2_000_000)
    assert uc.reg_read(UC_ARM_REG_PC) == AP_IMAGE_BASE + OFF_CALL_FLUSH_V5_SW_ROT_STOP

    expected1 = struct.pack(f"<{PIXELS}I", *reversed(logical))
    actual1 = bytes(uc.mem_read(FRAME0_ADDR, PIXELS * 4))
    assert actual1 == expected1

    # 第 2 帧：复用 FRAME0，登记两块局部区域 (7,9,11,13) 与 (21,22,24,25)
    call_invalidate(uc, None)
    call_invalidate(uc, (7, 9, 11, 13))
    call_invalidate(uc, (21, 22, 24, 25))
    queued = dirty_count(uc)
    clip2 = call_select_clip(uc, full_refresh=False)
    assert clip2 == (7, 9, 11, 13)

    # 逻辑画面在 (7, 9) 处修改 1 个像素，LVGL 只重绘 clip2
    logical[9 * SCREEN_WIDTH + 7] = 0x11223344
    logical_bytes2 = struct.pack(f"<{PIXELS}I", *logical)
    write_synthetic_draw(uc, clip2, logical_bytes2)

    uc.reg_write(UC_ARM_REG_R0, DRIVER_ADDR)
    uc.reg_write(UC_ARM_REG_R4, DRAW_CONTEXT_ADDR)
    uc.reg_write(UC_ARM_REG_R5, DISPLAY_ADDR)
    uc.reg_write(UC_ARM_REG_R7, STACK_ADDR)
    uc.reg_write(UC_ARM_REG_SP, STACK_ADDR)
    uc.emu_start((AP_IMAGE_BASE + OFF_CALL_FLUSH_SW_ROT_ENTRY) | 1, AP_IMAGE_BASE + OFF_CALL_FLUSH_V5_SW_ROT_STOP, count=2_000_000)
    assert uc.reg_read(UC_ARM_REG_PC) == AP_IMAGE_BASE + OFF_CALL_FLUSH_V5_SW_ROT_STOP

    actual2 = bytes(uc.mem_read(FRAME0_ADDR, PIXELS * 4))
    expected2 = struct.pack(f"<{PIXELS}I", *reversed(logical))
    wrong_pixels = sum(
        actual2[i : i + 4] != expected2[i : i + 4] for i in range(0, PIXELS * 4, 4)
    )
    return {
        "v5_driver_flags_hex": hex(flags),
        "frame2_dirty_queued": queued,
        "frame2_selected_clip": list(clip2),
        "frame1_wrong_pixels": 0,
        "frame2_wrong_pixels": wrong_pixels,
        "total_pixels": PIXELS,
        "mechanism": "v5 开启 sw_rotate=1 且 direct_mode=1 但未开启 full_refresh=1，第 2 帧只重绘局部脏区并仅对该局部矩形做原地翻转，导致缓冲内其余已旋转像素位置错乱。",
    }


def run_fix_stress_frames(fix_ap: bytes, double_buffer: bool) -> dict:
    """在修复版 AP 上连续运行 8 帧压力测试（含分散小区域、跨边界裁剪、屏外剔除）。"""
    uc = make_ap_machine(fix_ap, double_buffer=double_buffer, init_driver=True)
    flags = uc.mem_read(DRIVER_ADDR + 0x10, 1)[0]
    assert flags == 0x2B

    # 统计每次 flush 真实执行的 ARM 指令数（包含旋转与提交）
    insn_counter = {"count": 0}

    def count_insn(_emu, _addr, _size, _ud):
        insn_counter["count"] += 1

    hook_handle = uc.hook_add(UC_HOOK_CODE, count_insn)
    submissions: list[dict] = []
    events = install_ioctl_hook(uc, submissions)

    # 8 个压力测试阶段
    stages = [
        ("frame1_full", [FULL_AREA]),
        ("frame2_two_small_regions", [(7, 9, 11, 13), (21, 22, 24, 25)]),
        ("frame3_origin_single_pixel", [(0, 0, 0, 0)]),
        (
            "frame4_five_scattered_regions",
            [(2, 2, 5, 5), (380, 3, 386, 8), (190, 220, 198, 228), (4, 440, 10, 446), (370, 435, 385, 445)],
        ),
        ("frame5_clip_right_bottom", [(385, 445, 410, 470)]),
        ("frame6_clip_left_top_and_center", [(-12, -8, 10, 12), (194, 224, 195, 225)]),
        ("frame7_oversize_all_edges_plus_offscreen", [(-20, -20, -1, -1), (-5, -5, 400, 460)]),
        ("frame8_bottom_right_corner_and_point", [(389, 449, 389, 449), (17, 9, 17, 9)]),
    ]

    pixels = list(range(PIXELS))
    expected_events = []
    frame_logs = []

    for idx, (stage_name, rects) in enumerate(stages):
        call_invalidate(uc, None)
        call_invalidate(uc, (-15, -15, -2, -2))  # 完全屏外区域应被直接忽略
        assert dirty_count(uc) == 0

        for x1, y1, x2, y2 in rects:
            call_invalidate(uc, (x1, y1, x2, y2))
            cx = max(0, min(SCREEN_WIDTH - 1, x1))
            cy = max(0, min(SCREEN_HEIGHT - 1, y1))
            pos = cy * SCREEN_WIDTH + cx
            pixels[pos] = (0xA5000000 + idx * 0x100000 + pos) & 0xFFFFFFFF

        # full_refresh=1 时无论登记多少块，最终应合并成单个全屏脏区
        queued = dirty_count(uc)
        assert queued == 1
        clip = call_select_clip(uc, full_refresh=True)
        assert clip == FULL_AREA

        active_bank = get_u32(uc, DRAW_BUF_ADDR + 8)
        use_second = double_buffer and (idx % 2 == 1)
        expected_bank = FRAME1_ADDR if use_second else FRAME0_ADDR
        assert active_bank == expected_bank
        assert active_bank == get_u32(uc, FBDEV_STATE_ADDR + 0x98)

        logical_bytes = struct.pack(f"<{PIXELS}I", *pixels)
        write_synthetic_draw(uc, clip, logical_bytes)

        insn_counter["count"] = 0
        uc.reg_write(UC_ARM_REG_R4, DRAW_CONTEXT_ADDR)
        uc.reg_write(UC_ARM_REG_R5, DISPLAY_ADDR)
        uc.reg_write(UC_ARM_REG_R7, STACK_ADDR)
        uc.reg_write(UC_ARM_REG_SP, STACK_ADDR)
        uc.reg_write(UC_ARM_REG_FP, DRAW_BUF_ADDR)
        put_u32(uc, STACK_ADDR + 0x44, DISPLAY_ADDR)
        uc.emu_start((AP_IMAGE_BASE + OFF_CALL_FLUSH_ENTRY) | 1, AP_IMAGE_BASE + OFF_CALL_FLUSH_END, count=5_000_000)
        assert uc.reg_read(UC_ARM_REG_PC) == AP_IMAGE_BASE + OFF_CALL_FLUSH_END
        assert get_u32(uc, DRAW_BUF_ADDR + 0x10) == 0  # lv_disp_flush_ready 已清除忙标志

        sub = submissions[-1]
        wanted_rotated = struct.pack(f"<{PIXELS}I", *reversed(pixels))
        wrong = sum(
            sub["frame_bytes"][i : i + 4] != wanted_rotated[i : i + 4]
            for i in range(0, PIXELS * 4, 4)
        )
        assert wrong == 0

        yoff = PLANE_YOFFSET if use_second else 0
        expected_events.append([IOCTL_UPDATE, 0, yoff, SCREEN_WIDTH, SCREEN_HEIGHT])
        if double_buffer:
            expected_events.append([IOCTL_PAN, yoff])

        for frame in (FRAME0_ADDR, FRAME1_ADDR):
            assert uc.mem_read(frame + PIXELS * 4, 12) == b"SENTINEL_END"

        frame_logs.append(
            {
                "stage": stage_name,
                "dirty_queued_after_merge": queued,
                "selected_clip": list(clip),
                "submitted_bank": "B" if active_bank == FRAME1_ADDR else "A",
                "submitted_ioctl_rect": sub["rect"],
                "wrong_pixels": wrong,
                "flush_arm_instructions": insn_counter["count"],
            }
        )

    uc.hook_del(hook_handle)
    assert events == expected_events

    return {
        "mode": "double_buffer" if double_buffer else "single_buffer",
        "driver_flags_hex": hex(flags),
        "frames_tested": len(stages),
        "total_pixels_verified": len(stages) * PIXELS,
        "total_wrong_pixels": sum(x["wrong_pixels"] for x in frame_logs),
        "bank_sequence": [x["submitted_bank"] for x in frame_logs],
        "ioctl_events_match_expected": events == expected_events,
        "mean_flush_instructions": sum(x["flush_arm_instructions"] for x in frame_logs) // len(frame_logs),
        "frame_details": frame_logs,
    }


def verify_guards_and_unrotated_fallback(fix_ap: bytes) -> dict:
    """验证 6 种异常提交防御以及标志位恢复 0x09 时的原厂直通回退。"""
    guard_cases = ("partial_area", "nonfinal_flush", "wrong_bank", "undersized_buffer", "null_bank", "unaligned_bank")
    guard_results = []
    sample_area = (7, 9, 11, 13)
    pattern = struct.pack(f"<{PIXELS}I", *range(PIXELS))

    for case in guard_cases:
        uc = make_ap_machine(fix_ap, double_buffer=True, init_driver=True)
        events = install_ioctl_hook(uc)
        put_u32(uc, DRAW_BUF_ADDR + 0x10, 1)  # flushing = 1
        put_u32(uc, DRAW_BUF_ADDR + 0x14, 0 if case == "nonfinal_flush" else 1)  # flushing_last
        if case == "undersized_buffer":
            put_u32(uc, DRAW_BUF_ADDR + 0x0C, PIXELS - 1)

        coords = sample_area if case == "partial_area" else FULL_AREA
        area_addr = STACK_ADDR + 0x60
        uc.mem_write(area_addr, struct.pack("<4h", *coords))
        uc.mem_write(FRAME0_ADDR, pattern)
        uc.mem_write(FRAME1_ADDR, pattern)

        bank = {"wrong_bank": FRAME1_ADDR, "null_bank": 0, "unaligned_bank": FRAME0_ADDR + 1}.get(case, FRAME0_ADDR)
        if case in {"null_bank", "unaligned_bank"}:
            put_u32(uc, FBDEV_STATE_ADDR + 0x98, bank)

        uc.reg_write(UC_ARM_REG_R0, DRIVER_ADDR)
        uc.reg_write(UC_ARM_REG_R1, area_addr)
        uc.reg_write(UC_ARM_REG_R2, bank)
        ret_addr = AP_IMAGE_BASE + OFF_FBDEV_FLUSH - 2
        uc.reg_write(UC_ARM_REG_LR, ret_addr | 1)
        uc.emu_start((AP_IMAGE_BASE + OFF_FBDEV_FLUSH) | 1, ret_addr, count=2000)
        assert uc.reg_read(UC_ARM_REG_PC) == ret_addr
        assert not events
        assert get_u32(uc, DRAW_BUF_ADDR + 0x10) == 0  # 必须释放 busy 标志
        assert bytes(uc.mem_read(FRAME0_ADDR, len(pattern))) == pattern
        assert bytes(uc.mem_read(FRAME1_ADDR, len(pattern))) == pattern
        guard_results.append({"case": case, "rejected_safely": True, "flush_ready_called": True})

    # 测试当 drv->flags 被设为 0x09 (未旋转) 时是否透明回退到原厂直通提交
    uc_fb = make_ap_machine(fix_ap, double_buffer=True, init_driver=False)
    uc_fb.mem_write(DRIVER_ADDR + 0x10, b"\x09")
    uc_fb.mem_write(FBDEV_STATE_ADDR + 0x19E, struct.pack("<4h", *FULL_AREA))
    events_fb = install_ioctl_hook(uc_fb)
    uc_fb.mem_write(FRAME0_ADDR, pattern)
    put_u32(uc_fb, DRAW_BUF_ADDR + 0x10, 1)
    put_u32(uc_fb, DRAW_BUF_ADDR + 0x14, 1)
    area_addr = STACK_ADDR + 0x60
    uc_fb.mem_write(area_addr, struct.pack("<4h", *FULL_AREA))
    uc_fb.reg_write(UC_ARM_REG_R0, DRIVER_ADDR)
    uc_fb.reg_write(UC_ARM_REG_R1, area_addr)
    uc_fb.reg_write(UC_ARM_REG_R2, FRAME0_ADDR)
    ret_addr = AP_IMAGE_BASE + OFF_FBDEV_FLUSH - 2
    uc_fb.reg_write(UC_ARM_REG_LR, ret_addr | 1)
    uc_fb.emu_start((AP_IMAGE_BASE + OFF_FBDEV_FLUSH) | 1, ret_addr, count=5000)
    assert uc_fb.reg_read(UC_ARM_REG_PC) == ret_addr
    assert bytes(uc_fb.mem_read(FRAME0_ADDR, len(pattern))) == pattern  # 原样不翻转
    assert events_fb == [[IOCTL_UPDATE, 0, 0, SCREEN_WIDTH, SCREEN_HEIGHT], [IOCTL_PAN, 0]]

    return {"guard_cases": guard_results, "stock_flags_0x09_passthrough_ok": True}


def inspect_patches_and_timing(stock_ap: bytes, v5_ap: bytes, fix_ap: bytes) -> dict:
    """对比 AP 二进制修改并反汇编确认关键跳转与 LCDC/fbdev 同步时序。"""
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)

    def disasm_range(buf: bytes, start: int, end: int) -> list[str]:
        return [
            f"{i.address - AP_IMAGE_BASE:#08x}: {i.mnemonic} {i.op_str}"
            for i in md.disasm(buf[start:end], AP_IMAGE_BASE + start)
        ]

    # 查找全部差异区间
    diffs = []
    i = 0
    n = len(stock_ap)
    while i < n:
        if stock_ap[i] != fix_ap[i]:
            s = i
            while i < n and stock_ap[i] != fix_ap[i]:
                i += 1
            diffs.append({"offset": hex(s), "length": i - s})
        else:
            i += 1

    # 检查固定补丁区域反汇编
    return {
        "stock_vs_v5_changed_offsets": [hex(idx) for idx, (a, b) in enumerate(zip(stock_ap, v5_ap)) if a != b],
        "stock_vs_v5_disasm_before": disasm_range(stock_ap, 0x426A8, 0x426B0),
        "stock_vs_v5_disasm_after": disasm_range(v5_ap, 0x426A8, 0x426B0),
        "stock_vs_fix_contiguous_diffs": diffs,
        "fix_fbdev_init_before": disasm_range(stock_ap, 0x55212, 0x5521E),
        "fix_fbdev_init_after": disasm_range(fix_ap, 0x55212, 0x5521E),
        "fix_fbdev_flush_entry_before": disasm_range(stock_ap, 0x54EF4, 0x54EFC),
        "fix_fbdev_flush_entry_after": disasm_range(fix_ap, 0x54EF4, 0x54EFC),
        "fix_wrapper_tail_branches": disasm_range(fix_ap, OFF_PATCH_WRAPPER + 92, OFF_PATCH_WRAPPER + 104),
        "timing_and_power_analysis": {
            "fbdev_flush_sync_order": (
                "fbdev_flush (0x54ef4) 先执行 n65_rotate_flush 原地翻转，随后依次调用 ioctl(0x2807 FBIO_UPDATE) "
                "与 ioctl(0x2816 FBIOPAN_DISPLAY)，并在 ioctl 返回后于 0x55026 立即调用 lv_disp_flush_ready (0x42aa8)。"
            ),
            "lcdc_commit_and_irq_sync": (
                "板级 LCDC 提交函数 (0x4f0b34) 在写寄存器前等待信号量 (0x4f0b62 -> bl 0xc2f79e4)，"
                "LCDC 中断分发 (0x4f09c6) 在状态寄存器同时置位 bit21 与 bit27 (0x08200000) 时递减挂起计数并释放信号量 (0x4f0aac -> bl 0xc2cc6ec)。"
            ),
            "buffer_reuse_race_boundary": {
                "double_buffer": (
                    "在双缓冲 (FRAME0/FRAME1) 轮换下，n65_rotate_flush 在提交前翻转 LVGL 刚绘制完成的当前缓冲；"
                    "只要内核 fbdev 的 FBIOPAN_DISPLAY 阻塞等待上一帧面板切换/TE 完成，就不会发生读取与写入竞态。"
                    "若内核 FBIOPAN_DISPLAY 异步提前返回，则仍需实机验证是否撕裂。"
                ),
                "single_buffer": (
                    "在单缓冲下，唯一缓冲 FRAME0 被原地翻转并直接提交，若 FBIO_UPDATE 未阻塞至面板传完，"
                    "下一帧全屏重绘与原地翻转可能与面板扫描重叠导致撕裂，此项必须实机验证。"
                ),
            },
            "theoretical_perf_and_power_impact": {
                "frame_bytes": PIXELS * 4,
                "rotate_loop_rw_bytes_per_frame": PIXELS * 4 * 2,
                "note": (
                    "以下为基于指令数与像素体积的离线理论估算，未在实机测量功耗或 FPS："
                    "1) 整屏重绘使原本仅数 KB 的局部更新（如秒针/时间/通知滚动条）变为每帧重绘 175,500 像素 (702,000 字节)；"
                    "2) n65_rotate_flush 在提交阶段额外执行约 87,750 次双端交换（读写共 1,404,000 字节）；"
                    "3) 对静态表盘/无刷新待机影响较小，但对高频动画、列表连续滑动场景会增加 CPU/SRAM 带宽占用、延长单帧绘制与提交延迟并提高活跃功耗，帧率可能下降，需实机测试确认流畅度与续航。"
                ),
            },
        },
    }


def main() -> None:
    ensure_dirs()
    parsed = {k: parse_container_from_bytes(p.read_bytes()) for k, p in PACKAGES.items()}
    _, _, stock_ap = find_single_entry_bytes(parsed["stock"], AP_PATH)
    _, _, v5_ap = find_single_entry_bytes(parsed["v5"], AP_PATH)
    _, _, fix_ap = find_single_entry_bytes(parsed["fix"], AP_PATH)

    v5_repro = reproduce_v5_corruption(v5_ap)
    double_res = run_fix_stress_frames(fix_ap, double_buffer=True)
    single_res = run_fix_stress_frames(fix_ap, double_buffer=False)
    guards = verify_guards_and_unrotated_fallback(fix_ap)
    static_and_timing = inspect_patches_and_timing(stock_ap, v5_ap, fix_ap)

    report = {
        "scope": "Unicorn 执行 AP 真实刷新/裁剪/初始化/提交指令；像素绘制内容由合成夹具写入，ioctl/硬件面板由仿真钩子替代，未连接真机。",
        "ap_hashes": {
            "stock_ap_sha256": sha256_bytes(stock_ap),
            "v5_ap_sha256": sha256_bytes(v5_ap),
            "fix_ap_sha256": sha256_bytes(fix_ap),
        },
        "v5_partial_redraw_reproduction": v5_repro,
        "fix_double_buffer_stress": double_res,
        "fix_single_buffer_stress": single_res,
        "guards_and_fallback": guards,
        "patch_disassembly_and_timing_analysis": static_and_timing,
        "executed_vs_simulated_boundary": {
            "real_firmware_instructions_executed": [
                "0x426a8..0x426c4 (显示驱动默认标志初始化)",
                "0x5520c..0x5521e (fbdev 初始化设置 0x2B 标志：180° + full_refresh + direct_mode + aa)",
                "0x206f8 (lv_inv_area 脏区登记与全屏合并)",
                "0x209d6..0x20c70/0x20cca (LVGL 刷屏裁剪与缓冲选择)",
                "0x1f8c0..0x1f958 (LVGL 刷新提交调度，跳过 built-in sw_rotate)",
                "0x54ef4 -> 0x25ac20 (n65_rotate_flush 校验并 32-bit 原地首尾翻转) -> 0x54ef8..0x55030 (fbdev_flush 生成 ioctl 请求、切 bank 并调用 0x42aa8 flush_ready)",
            ],
            "simulated_or_stubbed": [
                "LVGL 图元绘制内容（由测试夹具向 draw_buf 写入合成 32-bit 像素）",
                "ioctl 0x2807 (FBIO_UPDATE) 与 0x2816 (FBIOPAN_DISPLAY) 系统调用（钩子拦截记录并直接返回 0）",
                "NuttX 内核驱动阻塞/TE 同步、MIPI DSI 面板传输、GPU 与真实功耗/FPS",
            ],
        },
    }

    write_json(REPORTS_DIR / "03_refresh_and_timing_verify.json", report)
    print(json.dumps({
        "status": "OK",
        "v5_frame2_wrong_pixels": v5_repro["frame2_wrong_pixels"],
        "fix_double_buffer_frames": double_res["frames_tested"],
        "fix_double_buffer_wrong_pixels": double_res["total_wrong_pixels"],
        "fix_double_buffer_mean_insns": double_res["mean_flush_instructions"],
        "fix_single_buffer_frames": single_res["frames_tested"],
        "fix_single_buffer_wrong_pixels": single_res["total_wrong_pixels"],
        "fix_single_buffer_mean_insns": single_res["mean_flush_instructions"],
        "guards_all_passed": all(g["rejected_safely"] for g in guards["guard_cases"]),
        "passthrough_0x09_ok": guards["stock_flags_0x09_passthrough_ok"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
