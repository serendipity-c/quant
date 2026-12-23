# -*- coding: utf-8 -*-
"""主力重建与换月复权测试：换月日收益必须等于新合约自身收益，不得混入跳价。"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.main_series import build_main_continuous, validate_adjusted_returns

FIELDS = ["trade_hiscode", "close", "settle", "volume", "oi", "pre_settle", "open", "high", "low", "amt", "ctd"]


def _block(rows: list[tuple]) -> pd.DataFrame:
    """构造与 parse_wind_daily 输出同构的块：rows = [(date, code, close, open, oi)]。"""
    df = pd.DataFrame(rows, columns=["date", "trade_hiscode", "close", "open", "oi"])
    idx = pd.DatetimeIndex(df["date"])
    out = pd.DataFrame(index=idx, columns=FIELDS, dtype=float)
    out["trade_hiscode"] = df["trade_hiscode"].values
    out["close"] = df["close"].values.astype(float)
    out["open"] = df["open"].values.astype(float)
    out["settle"] = out["close"]
    out["pre_settle"] = out["settle"].shift(1)
    out["volume"] = 1000.0
    out["oi"] = df["oi"].values.astype(float)
    return out


def _synthetic_two_contracts() -> dict[str, pd.DataFrame]:
    """两个合约 A/B：前 5 日主力为 A，第 6 日起 B 的持仓量反超成为主力。"""
    days = pd.bdate_range("2020-01-01", periods=8)
    # A: 100..104 → 摘牌前继续 105, 106, 107, 108
    a_close = [100, 101, 102, 103, 104, 105, 106, 107]
    # B: 上市即存在，前 5 日 99..103，第 6 日 103.5（制造换月跳价 -0.48%）
    b_close = [99, 100, 101, 102, 103, 103.5, 104, 104.5]
    a_oi = [1000, 1000, 1000, 1000, 1000, 800, 700, 600]
    b_oi = [900, 900, 900, 900, 900, 1000, 1100, 1200]
    rows_a = [(d, "T2003.CFE", c, c, o) for d, c, o in zip(days, a_close, a_oi)]
    rows_b = [(d, "T2006.CFE", c, c, o) for d, c, o in zip(days, b_close, b_oi)]
    # 主力序列块（00/01/02）：按持仓量映射
    main_codes = ["T2003.CFE"] * 5 + ["T2006.CFE"] * 3
    rows_00 = [(d, mc, (a_close[i] if mc == "T2003.CFE" else b_close[i]),
                None, (a_oi[i] if mc == "T2003.CFE" else b_oi[i]))
               for i, (d, mc) in enumerate(zip(days, main_codes))]
    # 00/01/02 三档需要并集覆盖 A、B 全部日期：01 档放非主力合约
    alt_codes = ["T2006.CFE"] * 5 + ["T2003.CFE"] * 3
    rows_01 = [(d, ac, (b_close[i] if ac == "T2006.CFE" else a_close[i]),
                None, (b_oi[i] if ac == "T2006.CFE" else a_oi[i]))
               for i, (d, ac) in enumerate(zip(days, alt_codes))]
    rows_02 = [(d, None, None, None, None) for d in days]
    return {
        "T00.CFE": _block(rows_00),
        "T01.CFE": _block(rows_01),
        "T02.CFE": _block(rows_02),
    }


def test_roll_adjusted_return_equals_new_contract_return() -> None:
    """核心检验：换月日复权收益 = 新合约当日收益（103.5/103-1），而不是跳价（103.5/104-1）。"""
    data = _synthetic_two_contracts()
    main_df, rolls, _ = build_main_continuous(data, "T", "oi")
    assert len(rolls) == 1
    roll_day = pd.Timestamp(rolls["换月日"].iloc[0])
    r_adj = main_df["adj_close"].pct_change().loc[roll_day]
    assert abs(r_adj - (103.5 / 103 - 1)) < 1e-12, "换月日复权收益≠新合约自身收益"
    # 未调整序列在换月日是跳价
    r_raw = main_df["close"].pct_change().loc[roll_day]
    assert abs(r_raw - (103.5 / 104 - 1)) < 1e-12


def test_validate_adjusted_returns_passes() -> None:
    """对账函数在正确复权下应报告浮点级偏差。"""
    data = _synthetic_two_contracts()
    main_df, rolls, _ = build_main_continuous(data, "T", "oi")
    assert validate_adjusted_returns(main_df, rolls) < 1e-8


def test_main_switch_follows_oi() -> None:
    """主力判定跟随持仓量：第 6 日起主力必须是 B（T2006）。"""
    data = _synthetic_two_contracts()
    main_df, _, _ = build_main_continuous(data, "T", "oi")
    assert main_df["main_code"].iloc[4] == "T2003.CFE"
    assert main_df["main_code"].iloc[5] == "T2006.CFE"
