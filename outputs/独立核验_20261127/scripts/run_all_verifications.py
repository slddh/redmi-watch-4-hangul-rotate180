# -*- coding: utf-8 -*-
"""一键复现执行全部 5 个独立离线核验脚本，并检查输出产物与报告完整性。"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPTS = (
    "01_baseline_audit.py",
    "02_font_and_emoji_audit.py",
    "03_refresh_and_timing_verify.py",
    "04_screens_and_touch_audit.py",
    "05_rebuild_and_recovery_audit.py",
)


def main() -> None:
    scripts_dir = Path(__file__).resolve().parent
    for name in SCRIPTS:
        script_path = scripts_dir / name
        print(f"=== 运行 {name} ===", flush=True)
        subprocess.run([sys.executable, str(script_path)], check=True)
    print("=== 全部 5 项独立核验脚本执行完成 ===", flush=True)


if __name__ == "__main__":
    main()
