# -*- coding: utf-8 -*-
"""
模块③ 第4课：风险模型的样本外检验（2025~2026 单独看）

目的：
    看 5 个风格因子的「纯因子收益」在 2025~2026 样本外 vs 2015~2024 样本内
    是否发生反转/变化，验证「风格轮动」的结论。

运行：python backtest/12_risk_model_oos.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_lib as lib
import factor_dsl as dsl

BASE_DIR = Path("data/hs300_2015_2024")
EPS = 1e-8
IS_START, IS_END = "20150101", "20241231"
OOS_START, OOS_END = "20250101", "20260630"
TRADING_DAYS = 252


def load_full_daily():
    old = lib.load_daily(BASE_DIR / "hs300_daily_all_stocks.csv")
    new = lib.load_daily(BASE_DIR / "hs300_daily_2026.csv")
    full = pd.concat([old, new], ignore_index=True)
    return full.drop_duplicates(["stock", "trade_date"]).sort_values(["stock", "trade_date"]).reset_index(drop=True)


def build_membership_with_weight(snapshots, trade_dates):
    snap = snapshots.copy()
    snap["trade_date"] = snap["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8)
    snap["con_code"] = snap["con_code"].astype(str)
    snap_dates = sorted(snap["trade_date"].unique())
    snap_groups = {d: g for d, g in snap.groupby("trade_date")}
    snap_array = np.array(snap_dates)
    rows = []
    for td in trade_dates:
        pos = np.searchsorted(snap_array, td, side="right") - 1
        if pos < 0:
            continue
        sd = snap_array[pos]
        m = snap_groups[sd][["con_code", "weight"]].rename(columns={"con_code": "stock", "weight": "index_weight"}).copy()
        m["trade_date"] = td
        rows.append(m)
    return pd.concat(rows, ignore_index=True)[["trade_date", "stock", "index_weight"]]


def load_full_membership_with_weight():
    old = pd.read_csv(BASE_DIR / "hs300_membership_daily.csv", dtype={"stock": str, "trade_date": str})
    old = old[["trade_date", "stock", "index_weight"]].copy()
    old["trade_date"] = old["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8)
    new_snap = pd.read_csv(BASE_DIR / "hs300_weight_snapshots_2026.csv", dtype={"con_code": str, "trade_date": str})
    new_daily = pd.read_csv(BASE_DIR / "hs300_daily_2026.csv", usecols=["trade_date"], dtype={"trade_date": str})
    new_dates = sorted(new_daily["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8).unique())
    new = build_membership_with_weight(new_snap, new_dates)
    full = pd.concat([old, new], ignore_index=True)
    return full.drop_duplicates(["stock", "trade_date"]).sort_values(["trade_date", "stock"]).reset_index(drop=True)


def main():
    daily = lib.add_returns_and_beta(load_full_daily())
    daily["mom20"] = dsl.ts_pctchange(daily, "close", 20)
    daily["vol20"] = dsl.ts_std(daily, "return", 20)
    daily["ret_over_amount"] = daily["return"].abs() / (daily["amount"] + EPS)
    daily["amihud20"] = dsl.ts_mean(daily, "ret_over_amount", 20)

    panel = load_full_membership_with_weight().merge(
        daily[["stock", "trade_date", "return", "beta", "mom20", "vol20", "amihud20"]],
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    )
    panel["size"] = np.log(panel["index_weight"] + EPS)

    exp_cols = ["beta", "size", "mom20", "vol20", "amihud20"]
    for c in exp_cols:
        panel[c] = panel.groupby("stock")[c].shift(1)
    for c in exp_cols:
        panel[f"z_{c}"] = panel.groupby("trade_date")[c].transform(lambda s: (s - s.mean()) / s.std())
    z_cols = [f"z_{c}" for c in exp_cols]

    reg = panel.dropna(subset=["return"] + z_cols)
    records = []
    for date, g in reg.groupby("trade_date"):
        if len(g) < 50:
            continue
        y = g["return"].values
        X = np.column_stack([np.ones(len(g))] + [g[c].values for c in z_cols])
        b, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
        records.append({"trade_date": date, "market": b[0],
                        "beta": b[1], "size": b[2], "momentum": b[3], "volatility": b[4], "liquidity": b[5]})
    f = pd.DataFrame(records).sort_values("trade_date").reset_index(drop=True)

    def period_stats(df):
        out = {}
        n_days = len(df)
        for name, col in [("市场", "market"), ("规模", "size"), ("动量", "momentum"),
                          ("波动率", "volatility"), ("流动性", "liquidity")]:
            s = df[col]
            ann = s.mean() * TRADING_DAYS
            vol = s.std(ddof=1) * np.sqrt(TRADING_DAYS)
            out[name] = (ann, ann / vol)
        return out

    is_df = f[(f["trade_date"] >= IS_START) & (f["trade_date"] <= IS_END)]
    oos_df = f[(f["trade_date"] >= OOS_START) & (f["trade_date"] <= OOS_END)]

    is_stats = period_stats(is_df)
    oos_stats = period_stats(oos_df)

    print("=" * 78)
    print("风格因子「纯收益」：样本内 2015~2024  vs  样本外 2025~2026")
    print("=" * 78)
    print(f"{'风格因子':<8}{'样本内年化':>12}{'样本内夏普':>12}{'样本外年化':>12}{'样本外夏普':>12}")
    print("-" * 78)
    for name in ["市场", "规模", "动量", "波动率", "流动性"]:
        is_ann, is_sh = is_stats[name]
        oos_ann, oos_sh = oos_stats[name]
        arrow = " ← 反转" if (is_ann * oos_ann < 0 and abs(oos_ann) > 0.01) else ""
        print(f"{name:<8}{is_ann:>11.2%}{is_sh:>12.2f}{oos_ann:>11.2%}{oos_sh:>12.2f}{arrow}")
    print("-" * 78)
    print("解读：")
    print("  - 「波动率」因子年化由负转正 = 低波动溢价在样本外【消失/反转】")
    print("  - 哪个因子箭头标了「反转」，就是它导致了之前的样本外转负")


if __name__ == "__main__":
    main()
