# -*- coding: utf-8 -*-
"""
模块② 第3步：样本外（OOS）检测 —— 2024 ~ 2026.06

目的：
    之前所有结果都是「样本内」（2015-2024 全样本）。本脚本做真正的样本外检验：
      训练期 2015~2023  →  定因子、定权重
      测试期 2024~2026.06  →  只看一次，当最终成绩

防过拟合纪律：
    - 因子：3 个低相关因子（来自 QuantaAlpha 库，非按测试期表现挑选）
    - 权重：等权（无 look-ahead）+ IC 加权（IC 只用 2015~2023 算，不碰测试期）
    - 回测：只在 2024~2026.06 上跑

运行：python backtest/07_oos_test.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import backtest_lib as lib
import factor_dsl as dsl

BASE_DIR = Path("data/hs300_2015_2024")
EPS = 1e-8

TRAIN_START, TRAIN_END = "20150101", "20231231"   # 训练期（定权重）
OOS_START, OOS_END = "20240101", "20260630"       # 样本外测试期

SAVE_PATH = Path("backtest/oos_result.csv")


# ---------------- 数据加载 ----------------
def load_full_daily():
    old = lib.load_daily(BASE_DIR / "hs300_daily_all_stocks.csv")
    new = lib.load_daily(BASE_DIR / "hs300_daily_2026.csv")
    full = pd.concat([old, new], ignore_index=True)
    full = full.drop_duplicates(["stock", "trade_date"]).sort_values(["stock", "trade_date"]).reset_index(drop=True)
    return full


def build_membership(snapshots, trade_dates):
    """把权重快照展开成每日成员表（np.searchsorted 找最近快照，PIT 无未来函数）。"""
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
        members = snap_groups[sd][["con_code", "weight"]].rename(
            columns={"con_code": "stock", "weight": "index_weight"}
        ).copy()
        members["trade_date"] = td
        members["snapshot_date"] = sd
        members["is_hs300_member"] = 1
        rows.append(members)
    return pd.concat(rows, ignore_index=True)[["trade_date", "stock"]]


def load_full_membership():
    old = lib.load_membership(BASE_DIR / "hs300_membership_daily.csv")
    new_snap = pd.read_csv(BASE_DIR / "hs300_weight_snapshots_2026.csv", dtype={"con_code": str, "trade_date": str})
    new_daily = pd.read_csv(BASE_DIR / "hs300_daily_2026.csv", usecols=["trade_date"], dtype={"trade_date": str})
    new_dates = sorted(new_daily["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8).unique())
    new = build_membership(new_snap, new_dates)
    full = pd.concat([old[["trade_date", "stock"]], new], ignore_index=True)
    full = full.drop_duplicates(["stock", "trade_date"]).sort_values(["trade_date", "stock"]).reset_index(drop=True)
    return full


# ---------------- 因子计算 ----------------
def compute_factors(daily):
    df = daily.copy()
    df["return"] = df.groupby("stock")["close"].pct_change(fill_method=None)

    # LowVol_252D = RANK(-TS_STD(return, 252))
    df["_neg_std252"] = -dsl.ts_std(df, "return", 252)
    df["LowVol_252D"] = dsl.rank_cs(df, "_neg_std252")

    # VolRetDivergence_20D = RANK(TS_MEAN(vol,20)) - RANK(TS_PCTCHANGE(close,20))
    df["_vol_mean20"] = dsl.ts_mean(df, "vol", 20)
    df["_close_ret20"] = dsl.ts_pctchange(df, "close", 20)
    df["VolRetDivergence_20D"] = dsl.rank_cs(df, "_vol_mean20") - dsl.rank_cs(df, "_close_ret20")

    # ExtremeReversal = 1 - 2*RANK(return)
    df["ExtremeReversal"] = 1 - 2 * dsl.rank_cs(df, "return")
    return df


def rank_ic(panel, factor):
    tmp = panel[["trade_date", factor, "future_return1"]].dropna()
    ics = []
    for date, g in tmp.groupby("trade_date"):
        if len(g) < lib.MIN_STOCK_NUM:
            continue
        if g[factor].nunique() < 2 or g["future_return1"].nunique() < 2:
            continue
        ic, _ = spearmanr(g[factor], g["future_return1"])
        if not pd.isna(ic):
            ics.append(ic)
    return float(np.mean(ics)) if ics else np.nan


# ---------------- 主流程 ----------------
def main():
    print("加载并拼接数据...")
    daily = compute_factors(lib.add_returns_and_beta(load_full_daily()))
    membership = load_full_membership()

    panel = membership.merge(
        daily[["stock", "trade_date", "future_return1", "beta", "LowVol_252D", "VolRetDivergence_20D", "ExtremeReversal"]],
        on=["stock", "trade_date"],
        how="inner",
        validate="one_to_one",
    )

    factors = ["LowVol_252D", "VolRetDivergence_20D", "ExtremeReversal"]
    print(f"面板日期范围：{panel['trade_date'].min()} ~ {panel['trade_date'].max()}")

    # ---- 1. 训练期 IC（2015~2023，不碰测试期）----
    train = panel[(panel["trade_date"] >= TRAIN_START) & (panel["trade_date"] <= TRAIN_END)]
    ics = {f: rank_ic(train, f) for f in factors}
    ic_sum = sum(ics.values())
    weights_equal = {f: 1 / len(factors) for f in factors}
    weights_ic = {f: ics[f] / ic_sum for f in factors}

    print("\n" + "=" * 72)
    print("训练期（2015~2023）因子 IC 与权重")
    print("=" * 72)
    for f in factors:
        print(f"  {f:<22} IC={ics[f]:+.4f}   等权={weights_equal[f]:.3f}   IC权={weights_ic[f]:.3f}")

    # ---- 2. 标准化 + 合成（用训练期权重）----
    for f in factors:
        panel[f"{f}_z"] = dsl.zscore_cs(panel, f)
    panel["score_equal"] = sum(panel[f"{f}_z"] * weights_equal[f] for f in factors)
    panel["score_ic"] = sum(panel[f"{f}_z"] * weights_ic[f] for f in factors)

    # ---- 3. 只在测试期（2024~2026.06）回测 ----
    oos = panel[(panel["trade_date"] >= OOS_START) & (panel["trade_date"] <= OOS_END)].copy()
    all_dates = sorted(oos["trade_date"].unique())
    rebalance_dates = lib.month_end_dates(oos)
    mkt_ret = oos.pivot_table(index="trade_date", columns="stock", values="future_return1").mean(axis=1)

    print("\n" + "=" * 72)
    print(f"样本外回测（{OOS_START} ~ {OOS_END}）")
    print("=" * 72)
    header = f"{'组合':<24}{'年化收益':>10}{'夏普':>7}{'最大回撤':>10}{'实现的β':>9}"
    print(header)
    print("-" * 72)

    results = []
    combos = [(f, f) for f in factors] + [("等权合成", "score_equal"), ("IC加权合成", "score_ic")]
    for name, col in combos:
        w = lib.build_rebalance_weights(oos, rebalance_dates, col, beta_neutral=True)
        wm = lib.build_daily_weight_matrix(w, all_dates)
        rm = lib.build_daily_return_matrix(oos, wm.index, wm.columns)
        m = lib.evaluate(wm, rm, mkt_ret)
        results.append({"组合": name, **{k: m[k] for k in ["annual_ret", "sharpe", "max_dd", "realized_beta"]}})
        print(
            f"{name:<24}{m['annual_ret']:>10.2%}{m['sharpe']:>7.2f}{m['max_dd']:>10.2%}{m['realized_beta']:>9.3f}"
        )
    print("-" * 72)

    pd.DataFrame(results).to_csv(SAVE_PATH, index=False, encoding="utf-8-sig")
    print(f"结果已保存：{SAVE_PATH}")


if __name__ == "__main__":
    main()
