# -*- coding: utf-8 -*-
"""
模块② 第4步：因子衰减逐年拆解

目的：
    样本外检验发现 LowVol_252D 在 2024~2026 转负。本脚本逐年拆解，
    看「低波动多空」是哪一年开始失效的，并对照市场收益，判断是否与
    风格切换（高波动/高beta 跑赢）对应。

输出：
    逐年表：低波动多空收益（beta中性） vs 市场等权收益

运行：python backtest/08_factor_decay_analysis.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_lib as lib
import factor_dsl as dsl

BASE_DIR = Path("data/hs300_2015_2024")
SAVE_PATH = Path("backtest/lowvol_yearly.csv")


def load_full_daily():
    old = lib.load_daily(BASE_DIR / "hs300_daily_all_stocks.csv")
    new = lib.load_daily(BASE_DIR / "hs300_daily_2026.csv")
    full = pd.concat([old, new], ignore_index=True)
    return full.drop_duplicates(["stock", "trade_date"]).sort_values(["stock", "trade_date"]).reset_index(drop=True)


def build_membership(snapshots, trade_dates):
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
        members = snap_groups[sd][["con_code", "weight"]].rename(columns={"con_code": "stock"})[["stock"]].copy()
        members["trade_date"] = td
        rows.append(members)
    return pd.concat(rows, ignore_index=True)[["trade_date", "stock"]]


def main():
    daily = lib.add_returns_and_beta(load_full_daily())
    daily["_neg_std252"] = -dsl.ts_std(daily, "return", 252)
    daily["LowVol_252D"] = dsl.rank_cs(daily, "_neg_std252")

    # 成员表
    old_mem = lib.load_membership(BASE_DIR / "hs300_membership_daily.csv")
    new_snap = pd.read_csv(BASE_DIR / "hs300_weight_snapshots_2026.csv", dtype={"con_code": str, "trade_date": str})
    new_daily_dates = sorted(daily[daily["trade_date"] >= "20250101"]["trade_date"].unique())
    new_mem = build_membership(new_snap, new_daily_dates)
    membership = pd.concat([old_mem, new_mem]).drop_duplicates(["stock", "trade_date"])

    panel = membership.merge(
        daily[["stock", "trade_date", "future_return1", "beta", "LowVol_252D"]],
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    )

    # 全期 beta 中性多空
    all_dates = sorted(panel["trade_date"].unique())
    rebalance_dates = lib.month_end_dates(panel)
    weight_df = lib.build_rebalance_weights(panel, rebalance_dates, "LowVol_252D", beta_neutral=True)
    weight_mat = lib.build_daily_weight_matrix(weight_df, all_dates)
    return_mat = lib.build_daily_return_matrix(panel, weight_mat.index, weight_mat.columns)

    gross = (weight_mat * return_mat).sum(axis=1)
    turnover = lib.compute_turnover(weight_mat)
    net_ls = gross - turnover * lib.ONE_WAY_FEE

    mkt = panel.pivot_table(index="trade_date", columns="stock", values="future_return1").mean(axis=1)

    # 逐年聚合
    def annual(series):
        s = pd.Series(series.values, index=series.index)
        return (1 + s).groupby(s.index.str[:4]).prod() - 1

    ls_annual = annual(net_ls)
    mkt_annual = annual(mkt)

    print("=" * 62)
    print("低波动多空（beta中性）逐年收益 vs 市场等权收益")
    print("=" * 62)
    print(f"{'年份':<8}{'低波动多空':>14}{'市场(等权)':>14}")
    print("-" * 62)
    for y in ls_annual.index:
        ls = ls_annual[y]
        mk = mkt_annual.get(y, np.nan)
        flag = "  ← 反转" if (y >= "2024" and ls < 0) else ""
        print(f"{y:<8}{ls:>13.2%}{mk:>13.2%}{flag}")
    print("-" * 62)

    out = pd.DataFrame({"year": ls_annual.index, "lowvol_ls": ls_annual.values, "market": mkt_annual.reindex(ls_annual.index).values})
    out.to_csv(SAVE_PATH, index=False, encoding="utf-8-sig")
    print(f"结果已保存：{SAVE_PATH}")


if __name__ == "__main__":
    main()
