# -*- coding: utf-8 -*-
"""简易测试跑器（不依赖 pytest）：

    python -P tests/run_tests.py
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))            # 测试模块互相导入
sys.path.insert(0, str(_HERE.parent))     # 项目根，用于导入 src/config

import test_backtest
import test_carry_cond
import test_factors
import test_main_series
import test_tsmom


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    modules = [test_factors, test_backtest, test_main_series, test_tsmom, test_carry_cond]
    passed, failed = 0, 0
    for mod in modules:
        for name in sorted(dir(mod)):
            if name.startswith("test_") and callable(getattr(mod, name)):
                try:
                    getattr(mod, name)()
                    print(f"[通过] {mod.__name__}.{name}")
                    passed += 1
                except Exception:
                    print(f"[失败] {mod.__name__}.{name}")
                    traceback.print_exc()
                    failed += 1
    print(f"\n合计: {passed} 通过, {failed} 失败")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
