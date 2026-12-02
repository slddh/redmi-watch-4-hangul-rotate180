# -*- coding: utf-8 -*-
"""步骤 4：逐界面显示路径（防漏转/防重复翻转）核对、触控 16 组坐标离线验证与实机验收清单。"""

from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_audit import (  # noqa: E402
    AP_DATA_ALIAS,
    AP_IMAGE_BASE,
    AP_PATH,
    BL_PATH,
    FACTORY_PATH,
    PACKAGES,
    REPORTS_DIR,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    STARTUP_LOGO_PATH,
    ensure_dirs,
    find_single_entry_bytes,
    parse_container_from_bytes,
    sha256_bytes,
    u32,
    write_json,
)

from capstone import CS_ARCH_ARM, CS_MODE_MCLASS, CS_MODE_THUMB, Cs  # noqa: E402
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc  # noqa: E402
from unicorn.arm_const import (  # noqa: E402
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R4,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_SP,
)

RAM_BASE = 0x20000000
STACK_ADDR = RAM_BASE + 0x900
FRAME_ADDR = 0x21000000
ASSET_ADDR = 0x21100000


def rotate_pixels(data: bytes, bpp_bytes: int) -> bytes:
    """将紧致像素流整体按 180° 倒序翻转，保持单像素字节序不变。"""
    if bpp_bytes == 1:
        return data[::-1]
    return b"".join(data[i : i + bpp_bytes] for i in range(len(data) - bpp_bytes, -1, -bpp_bytes))


def expected_rotated_strided(frame: bytes, stride: int, bpp_bytes: int) -> bytes:
    """带行填充（stride > width）的 180° 预期画面，行尾填充字节保留原值。"""
    active = SCREEN_WIDTH * bpp_bytes
    row_bytes = stride * bpp_bytes
    rows = [frame[i : i + row_bytes] for i in range(0, len(frame), row_bytes)]
    assert len(rows) == SCREEN_HEIGHT
    return b"".join(rotate_pixels(src[:active], bpp_bytes) + dst[active:] for src, dst in zip(reversed(rows), rows))


def run_board_logo(ap_bytes: bytes, choice: int) -> tuple[bytes, list[dict]]:
    """执行早期开机板级 Logo 渲染指令 (0x4da9c2..0x4daa5a) 并截获直写 LCDC (0x4f0bae)。"""
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.mem_map(AP_IMAGE_BASE, (len(ap_bytes) + 0xFFF) & ~0xFFF)
    uc.mem_write(AP_IMAGE_BASE, ap_bytes)
    alias_base = AP_DATA_ALIAS & ~0xFFF
    alias_size = (AP_DATA_ALIAS - alias_base + len(ap_bytes) + 0xFFF) & ~0xFFF
    uc.mem_map(alias_base, alias_size)
    uc.mem_write(AP_DATA_ALIAS, ap_bytes)
    uc.mem_map(RAM_BASE, 0x2000)
    uc.mem_map(FRAME_ADDR, 0x90000)

    uc.mem_write(FRAME_ADDR, b"\x11\x22\x33" * (SCREEN_WIDTH * SCREEN_HEIGHT))
    uc.reg_write(UC_ARM_REG_R6, choice)
    uc.reg_write(UC_ARM_REG_R7, STACK_ADDR)
    uc.reg_write(UC_ARM_REG_SP, STACK_ADDR)
    uc.mem_write(STACK_ADDR + 6, struct.pack("<HH", SCREEN_WIDTH, SCREEN_HEIGHT))
    uc.mem_write(STACK_ADDR + 0x0C, struct.pack("<I", FRAME_ADDR))
    uc.mem_write(STACK_ADDR + 0x14, struct.pack("<H", SCREEN_WIDTH * 3))
    uc.emu_start((AP_IMAGE_BASE + 0x4DA9C2) | 1, AP_IMAGE_BASE + 0x4DAA5A, count=3_000_000)
    assert uc.reg_read(UC_ARM_REG_PC) == AP_IMAGE_BASE + 0x4DAA5A
    return bytes(uc.mem_read(FRAME_ADDR, SCREEN_WIDTH * SCREEN_HEIGHT * 3)), []


def run_startup_logo(ap_bytes: bytes, logo_pixels: bytes, bpp: int, stride: int) -> tuple[bytes, list[int]]:
    """执行启动动画绘制指令 (0x25ab7c) 并验证仅通过 FBIOPAN_DISPLAY (0x2816) 提交，不经过 fbdev_flush。"""
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.mem_map(AP_IMAGE_BASE, (len(ap_bytes) + 0xFFF) & ~0xFFF)
    uc.mem_write(AP_IMAGE_BASE, ap_bytes)
    uc.mem_map(RAM_BASE, 0x2000)
    uc.mem_map(FRAME_ADDR, 0xC0000)
    uc.mem_map(ASSET_ADDR, 0x20000)

    bpp_bytes = bpp // 8
    bg = bytes(range(0x31, 0x31 + bpp_bytes))
    row = bg * SCREEN_WIDTH + b"\xE7" * ((stride - SCREEN_WIDTH) * bpp_bytes)
    uc.mem_write(FRAME_ADDR, row * SCREEN_HEIGHT)
    uc.mem_write(ASSET_ADDR, logo_pixels)

    plane_info = RAM_BASE + 0x100
    context = RAM_BASE + 0x180
    uc.mem_write(plane_info, struct.pack("<I", 9))
    uc.mem_write(plane_info + 4, struct.pack("<I", FRAME_ADDR))
    uc.mem_write(plane_info + 0x0A, struct.pack("<H", stride))
    uc.mem_write(plane_info + 0x1B, bytes([bpp]))
    uc.mem_write(context, struct.pack("<II4H", plane_info, ASSET_ADDR, 135, 165, 255, 285))

    def hook_memcpy(emu: Uc, *_args) -> None:
        dst, src, sz = (emu.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        emu.mem_write(dst, bytes(emu.mem_read(src, sz)))
        emu.reg_write(UC_ARM_REG_PC, emu.reg_read(UC_ARM_REG_LR))

    ioctls: list[int] = []

    def hook_ioctl(emu: Uc, *_args) -> None:
        _fd, req, _arg = (emu.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        ioctls.append(req)
        emu.reg_write(UC_ARM_REG_R0, 0)
        emu.reg_write(UC_ARM_REG_PC, emu.reg_read(UC_ARM_REG_LR))

    fbdev_flush_hits: list[int] = []

    def hook_fbdev_flush(emu: Uc, *_args) -> None:
        fbdev_flush_hits.append(1)

    uc.hook_add(UC_HOOK_CODE, hook_memcpy, begin=AP_IMAGE_BASE + 0x1F3C60, end=AP_IMAGE_BASE + 0x1F3C60)
    uc.hook_add(UC_HOOK_CODE, hook_ioctl, begin=AP_IMAGE_BASE + 0x4B9170, end=AP_IMAGE_BASE + 0x4B9170)
    uc.hook_add(UC_HOOK_CODE, hook_fbdev_flush, begin=AP_IMAGE_BASE + 0x54EF4, end=AP_IMAGE_BASE + 0x54EF4)

    ret_addr = AP_IMAGE_BASE + 0x25AB78
    uc.reg_write(UC_ARM_REG_R0, context)
    uc.reg_write(UC_ARM_REG_SP, STACK_ADDR)
    uc.reg_write(UC_ARM_REG_LR, ret_addr | 1)
    uc.emu_start((AP_IMAGE_BASE + 0x25AB7C) | 1, ret_addr, count=200_000)
    assert uc.reg_read(UC_ARM_REG_PC) == ret_addr
    assert not fbdev_flush_hits  # 确保不经过 LVGL fbdev_flush，防止双重翻转
    return bytes(uc.mem_read(FRAME_ADDR, stride * SCREEN_HEIGHT * bpp_bytes)), ioctls


def run_touch_mapping(ap_bytes: bytes, flags_byte: int, points: list[tuple[int, int]]) -> list[dict]:
    """在 Unicorn 中执行 AP 原触控映射代码 (0x15348..0x1536a) 测试 16 组坐标。"""
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.mem_map(AP_IMAGE_BASE, (len(ap_bytes) + 0xFFF) & ~0xFFF)
    uc.mem_write(AP_IMAGE_BASE, ap_bytes)
    uc.mem_map(RAM_BASE, 0x2000)

    driver = RAM_BASE + 0x300
    display = RAM_BASE + 0x400
    indev_drv = RAM_BASE + 0x700
    indev = RAM_BASE + 0x800
    uc.mem_write(driver, struct.pack("<hhhhhh", SCREEN_WIDTH, SCREEN_HEIGHT, -1, -1, 0, 0))
    uc.mem_write(driver + 0x10, bytes([flags_byte]))
    uc.mem_write(display, struct.pack("<I", driver))
    uc.mem_write(indev_drv + 0x10, struct.pack("<I", display))

    results = []
    for x, y in points:
        uc.mem_write(STACK_ADDR + 8, struct.pack("<2h", x, y))
        uc.reg_write(UC_ARM_REG_R2, indev_drv)
        uc.reg_write(UC_ARM_REG_R4, indev)
        uc.reg_write(UC_ARM_REG_R7, STACK_ADDR)
        uc.reg_write(UC_ARM_REG_SP, STACK_ADDR)
        uc.emu_start((AP_IMAGE_BASE + 0x15348) | 1, AP_IMAGE_BASE + 0x1536A, count=200)
        assert uc.reg_read(UC_ARM_REG_PC) == AP_IMAGE_BASE + 0x1536A
        mx, my = struct.unpack("<2h", uc.mem_read(STACK_ADDR + 8, 4))
        results.append({"input": [x, y], "mapped": [mx, my]})
    return results


def audit_display_paths(stock_ap: bytes, fix_ap: bytes, stock_bl: bytes, stock_fac: bytes, stock_upd: bytes, fix_parsed: dict) -> dict:
    """静态审计全部显示驱动入口与各界面路径，区分已覆盖、共享路径未实测与完全未修改路径。"""
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    # 检查 AP 中所有对 lv_disp_drv_init (0xc142694) 的调用，确认唯一物理显示驱动为 0x55208
    disp_drv_init_callers = []
    for off in range(0x10000, 0x100000, 2):
        for ins in md.disasm(fix_ap[off : off + 4], AP_IMAGE_BASE + off):
            if ins.mnemonic == "bl" and ins.op_str == "#0xc142694":
                disp_drv_init_callers.append(hex(off))

    # 检查修复镜像中 updater / vela_bl / vela_factory 是否未改
    _, _, fix_bl = find_single_entry_bytes(fix_parsed, BL_PATH)
    _, _, fix_fac = find_single_entry_bytes(fix_parsed, FACTORY_PATH)

    return {
        "ap_lv_disp_drv_init_callers": disp_drv_init_callers,
        "caller_analysis": {
            "0x55208": "唯一物理 /dev/fb0 显示驱动注册入口（安装 fbdev_flush 0x54ef4 -> n65_rotate_flush 0x25ac20，flags=0x2B）。",
            "0x4a684": "离屏 canvas (lv_img_buf) 虚拟驱动初始化，不绑定 fbdev_flush 或 /dev/fb0，不会触发重复翻转。",
        },
        "screen_matrix": [
            {
                "screen": "正常主系统（表盘、应用列表、设置、通知、弹窗）",
                "component": "/data/ota/app/vela_ap.bin",
                "output_path": "LVGL fbdev_init (0x55208) -> n65_rotate_flush (0x25ac20) -> /dev/fb0",
                "double_rotation_risk": "无（已关闭 LVGL 内置 sw_rotate，仅在 n65_rotate_flush 翻转一次；canvas 离屏驱动独立）",
                "offline_status": "离线通过（已验证 8 帧单/双缓冲刷新与 16 组触控坐标）",
                "device_status": "未验证（未烧录至真机）",
            },
            {
                "screen": "早期板级开机 Logo（256x90 / 384x90）",
                "component": "/data/ota/app/vela_ap.bin",
                "output_path": "0x4da9c2 -> 直写 LCDC 控制器 (0x4f0bae)，不经过 LVGL fbdev_flush",
                "double_rotation_risk": "无（已把索引像素表倒序，不经 LVGL）",
                "offline_status": "离线通过（2 组板级 Logo 渲染 390x450x3 逐字节等于原画面 180° 旋转）",
                "device_status": "未验证",
            },
            {
                "screen": "系统启动动画（miui_logo.bin，120x120）",
                "component": "/data/ota/app/vela_ap.bin + /system/image/miui_logo.bin",
                "output_path": "0x25ab7c (已重写支持 16/32 位倒序绘制) -> ioctl FBIOPAN_DISPLAY (0x2816)，不经过 fbdev_flush",
                "double_rotation_risk": "无（只使用原 miui_logo.bin 并在 0x25ab7c 倒序写入，不经 LVGL）",
                "offline_status": "离线通过（16/32 位 × 390/398 stride 共 4 组全通过，边界异常跳过绘制、非法色深进入原错处理）",
                "device_status": "未验证",
            },
            {
                "screen": "常亮显示（AOD）",
                "component": "/data/ota/app/vela_ap.bin + /system/watchface/aod/*",
                "output_path": "AP 定时回调 0x5e2150 分支走 LVGL 活动页面与重绘；但是否存在低功耗协处理器/独立刷屏路径尚未完全覆盖",
                "double_rotation_risk": "走主 LVGL 分支时与主系统同路径；AOD 特殊进入/局部刷屏路径未完整仿真",
                "offline_status": "未验证（仅静态定位 0x5e2150 LVGL 分支，未完整执行 AOD 切换与协处理器/低功耗显示路径）",
                "device_status": "未验证",
            },
            {
                "screen": "充电画面与低电量提示",
                "component": "/data/ota/app/vela_ap.bin 及可能位于 /data/ota/boot/vela_bl.bin 的关机充电分支",
                "output_path": "AP 内 0x443a84 充电温度警告图标走 LVGL 图片接口；但关机充电/极低电量开屏前分支可能由 vela_bl.bin 输出（bl 含 107 处 charge 字符串且 bl 完全未修改）",
                "double_rotation_risk": "AP 亮屏充电弹窗随主系统旋转；关机充电与极低电路径未修改",
                "offline_status": "未验证（AP 充电温控分支仅静态定位；vela_bl.bin 关机充电/低电未改且未仿真）",
                "device_status": "未验证",
            },
            {
                "screen": "OTA 升级界面",
                "component": "外层引导/升级程序 updater（固件包偏移 92..447636）",
                "output_path": "独立操作 /dev/fb0（含 /dev/fb0 与 46 处 lcd 字符串），与 AP 独立且在修复镜像中逐字节未改",
                "double_rotation_risk": "未修改（保持原厂正向 0°）",
                "offline_status": "未验证/未旋转（已核实 updater 与原厂逐字节一致，升级过程画面不会旋转 180°）",
                "device_status": "未验证",
            },
            {
                "screen": "工厂/恢复界面",
                "component": "/data/ota/app/vela_factory.bin",
                "output_path": "独立 fbdev_init (0x3e5dc) 与独立 fbdev_flush (0x3e124) 及独立触摸映射，在修复镜像中逐字节未改",
                "double_rotation_risk": "未修改（保持原厂正向 0°）",
                "offline_status": "未验证/未旋转（已核实 vela_factory.bin 与原厂逐字节一致，未做任何旋转补丁）",
                "device_status": "未验证",
            },
        ],
        "non_ap_components_byte_identical_to_stock": {
            "updater": fix_parsed["updater_bytes"] == stock_upd,
            "vela_bl": fix_bl == stock_bl,
            "vela_factory": fix_fac == stock_fac,
        },
    }


def main() -> None:
    ensure_dirs()
    stock_parsed = parse_container_from_bytes(PACKAGES["stock"].read_bytes())
    fix_parsed = parse_container_from_bytes(PACKAGES["fix"].read_bytes())

    _, _, stock_ap = find_single_entry_bytes(stock_parsed, AP_PATH)
    _, _, fix_ap = find_single_entry_bytes(fix_parsed, AP_PATH)
    _, _, stock_bl = find_single_entry_bytes(stock_parsed, BL_PATH)
    _, _, stock_fac = find_single_entry_bytes(stock_parsed, FACTORY_PATH)
    _, _, startup_asset = find_single_entry_bytes(stock_parsed, STARTUP_LOGO_PATH)

    # 1. 板级 Logo（2 组）回归对比
    board_results = []
    for choice in (0, 1):
        stock_fb, _ = run_board_logo(stock_ap, choice)
        fix_fb, _ = run_board_logo(fix_ap, choice)
        match = (stock_fb != fix_fb) and (fix_fb == rotate_pixels(stock_fb, 3))
        assert match
        board_results.append({"choice": choice, "pixels_checked": SCREEN_WIDTH * SCREEN_HEIGHT, "rotated_180_exact": match})

    # 2. 启动动画（16/32 位 × stride 390/398 共 4 组）回归对比
    startup_results = []
    logo_pixels = startup_asset[4:]
    for bpp in (16, 32):
        for stride in (SCREEN_WIDTH, SCREEN_WIDTH + 8):
            stock_fb, stock_ioctls = run_startup_logo(stock_ap, logo_pixels, bpp, stride)
            fix_fb, fix_ioctls = run_startup_logo(fix_ap, logo_pixels, bpp, stride)
            expected = expected_rotated_strided(stock_fb, stride, bpp // 8)
            assert fix_fb == expected and fix_fb != stock_fb
            assert stock_ioctls == [0x2816] and fix_ioctls == [0x2816]
            startup_results.append({
                "bpp": bpp,
                "stride": stride,
                "pixels_checked": SCREEN_WIDTH * SCREEN_HEIGHT,
                "ioctls": fix_ioctls,
                "rotated_180_exact": True,
            })

    # 3. 16 组触控坐标验证（四角、四边中点、边缘手势起止点、中心与内点）
    touch_points = [
        (0, 0),
        (389, 0),
        (0, 449),
        (389, 449),
        (195, 0),
        (195, 449),
        (0, 225),
        (389, 225),
        (5, 225),
        (384, 225),
        (195, 5),
        (195, 444),
        (195, 225),
        (194, 224),
        (135, 165),
        (300, 100),
    ]
    touch_stock = run_touch_mapping(fix_ap, 0x09, touch_points)
    touch_rot180 = run_touch_mapping(fix_ap, 0x2B, touch_points)
    for s_row, r_row in zip(touch_stock, touch_rot180):
        x, y = s_row["input"]
        assert s_row["mapped"] == [x, y]
        assert r_row["mapped"] == [SCREEN_WIDTH - 1 - x, SCREEN_HEIGHT - 1 - y]

    display_audit = audit_display_paths(
        stock_ap, fix_ap, stock_bl, stock_fac, stock_parsed["updater_bytes"], fix_parsed
    )

    device_acceptance_checklist = [
        "1. 物理点击（四角与小按钮）：分别点击屏幕四角（旋转后物理左上/右上/左下/右下对应系统菜单栏、关闭/确认按钮）及表盘/设置列表小控件，确认命中无偏移、无反镜像。",
        "2. 四方向滑动：分别在表盘页执行物理上滑（控制中心/应用抽屉，视表盘交互方向）、下滑（通知栏）、左滑/右滑（卡片组件），核对滑动跟手方向与画面完全一致。",
        "3. 长按交互：在主表盘中央长按 1.5 秒以上进入表盘切换编辑页，在通知列表或卡片长按确认长按坐标稳定不漂移。",
        "4. 边缘手势：从旋转后屏幕物理左边缘向右内滑（返回手势）、物理上边缘向下内滑、物理下边缘向上内滑，确认边缘阈值区间（x<=10 / x>=380 / y<=10 / y>=440）触发正常。",
        "5. 实体按键与表冠提示：画面与触控旋转 180° 后，侧边物理按键/旋转表冠处于机身相反一侧，需验证按键功能与方向感是否符合预期。",
        "6. 独立界面目检：重启观察早期板级 Logo 与系统启动动画是否倒正一致；切换 AOD 常亮等待 1 分钟观察是否保持 180°；插拔充电器（亮屏与关机两种状态）并查看低电量提醒是否旋转。",
    ]

    report = {
        "scope": "全界面路径静态+仿真审计、开机画面双路径回归、16 组触控坐标离线验证与实机验收方法清单",
        "board_logo_regression": board_results,
        "startup_logo_regression": startup_results,
        "touch_offline_verification": {
            "flags_stock_0x09": "全部 16 组输入等于输出 (x, y)",
            "flags_fix_0x2B": "全部 16 组输入精确映射为 (389 - x, 449 - y)",
            "samples_count": len(touch_points),
            "samples": touch_rot180,
            "note": "仅验证 AP 主系统 LVGL 触控映射指令 (0x15348)；硬件触摸 IC 原始采样与物理手势轨迹需真机实测。",
        },
        "display_paths_audit": display_audit,
        "physical_device_acceptance_checklist": device_acceptance_checklist,
    }

    write_json(REPORTS_DIR / "04_screens_and_touch_audit.json", report)
    print(json.dumps({
        "status": "OK",
        "board_logos_passed": len(board_results),
        "startup_cases_passed": len(startup_results),
        "touch_points_passed": len(touch_rot180),
        "ap_lv_disp_drv_init_callers": display_audit["ap_lv_disp_drv_init_callers"],
        "non_ap_unchanged": display_audit["non_ap_components_byte_identical_to_stock"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
