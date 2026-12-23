# -*- coding: utf-8 -*-
"""
模块③ 第2课：构建风格风险模型（横截面因子回归）

目的：
    把之前「单维中性化」（β/市值/行业各做一次）升级为「多维风险模型」——
    每天做一次横截面回归，把所有风格因子的贡献一次性拆开。

原理：
    r_i = f0 + f_beta·X_beta + f_size·X_size + f_mom·X_mom + f_vol·X_vol + f_liq·X_liq + ε_i
    - X_* 是每只股票在各风格上的暴露（先截面 Z-score 标准化）
    - f_* 是回归系数 = 每个风格因子「今天值多少钱」（纯因子收益）
    - ε_i 是残差 = 去掉所有风格后的特异收益（纯 alpha）

5 个风格因子（全部 OHLCV 可算）：
    市场(beta, 60日) / 规模(log市值) / 动量(20日) / 波动率(20日) / 流动性(Amihud 20日)

运行：python backtest/10_risk_model.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_lib as lib
import factor_dsl as dsl

BASE_DIR = Path("data/hs300_2015_2024")
EPS = 1e-8

SAVE_PATH = Path("backtest/risk_model_factor_returns.csv")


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
    # ---- 1. 计算暴露 ----
    daily = lib.add_returns_and_beta(load_full_daily())  # 已有 return / beta
    daily["mom20"] = dsl.ts_pctchange(daily, "close", 20)              # 动量：20日涨跌
    daily["vol20"] = dsl.ts_std(daily, "return", 20)                   # 波动率：20日标准差
    daily["ret_over_amount"] = daily["return"].abs() / (daily["amount"] + EPS)
    daily["amihud20"] = dsl.ts_mean(daily, "ret_over_amount", 20)      # 流动性：Amihud 非流动性

    panel = load_full_membership_with_weight().merge(
        daily[["stock", "trade_date", "return", "beta", "mom20", "vol20", "amihud20"]],
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    )
    panel["size"] = np.log(panel["index_weight"] + EPS)

    exp_cols = ["beta", "size", "mom20", "vol20", "amihud20"]

    # ---- 2. 暴露滞后一天（PIT：用 t-1 的暴露解释 t 的收益）----
    for c in exp_cols:
        panel[c] = panel.groupby("stock")[c].shift(1)

    # ---- 3. 截面 Z-score 标准化 ----
    for c in exp_cols:
        panel[f"z_{c}"] = panel.groupby("trade_date")[c].transform(lambda s: (s - s.mean()) / s.std())

    # ---- 4. 每天横截面回归：r = f0 + Σ f_k · z_k + ε ----
    z_cols = [f"z_{c}" for c in exp_cols]
    reg = panel.dropna(subset=["return"] + z_cols)

    records = []
    for date, g in reg.groupby("trade_date"):
        if len(g) < 50:
            continue
        y = g["return"].values
        X = np.column_stack([np.ones(len(g))] + [g[c].values for c in z_cols])
        b, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
        records.append(
            {"trade_date": date, "market": b[0],
             "f_beta": b[1], "f_size": b[2], "f_mom": b[3], "f_vol": b[4], "f_liq": b[5]}
        )

    f = pd.DataFrame(records).sort_values("trade_date").reset_index(drop=True)
    f.to_csv(SAVE_PATH, index=False, encoding="utf-8-sig")

    # ---- 5. 输出：各风格因子的年化收益（纯因子收益）----
    TRADING_DAYS = 252
    n_days = len(f)
    n_years = n_days / TRADING_DAYS

    print("=" * 72)
    print("风格风险模型：5 个因子的「纯因子收益」（2015~2026）")
    print("=" * 72)
    print(f"{'风格因子':<16}{'日均收益':>12}{'年化收益':>12}{'年化波动':>12}{'夏普':>8}")
    print("-" * 72)
    for name, col in [("市场(beta)", "f_beta"), ("规模(size)", "f_size"),
                      ("动量(mom)", "f_mom"), ("波动率(vol)", "f_vol"), ("流动性(liq)", "f_liq")]:
        s = f[col]
        daily_mean = s.mean()
        ann = daily_mean * TRADING_DAYS
        vol = s.std(ddof=1) * np.sqrt(TRADING_DAYS)
        sharpe = ann / vol
        print(f"{name:<16}{daily_mean:>12.4%}{ann:>12.2%}{vol:>12.2%}{sharpe:>8.2f}")
    print("-" * 72)
    print("解读：")
    print("  - 「波动率」因子收益为负 = 低波动股票跑赢（低波动溢价），这是纯化后的低波动 alpha")
    print("  - 「规模」因子收益为负 = 小盘股跑赢大盘股（A股小盘溢价）")
    print("  - 每个因子的收益都是「剔除其他风格后」的纯贡献")

    # ---- 6. 波动率因子的逐年表现（纯低波动是否仍周期性）----
    print("\n" + "=" * 72)
    print("纯波动率因子（剔除所有风格后）逐年收益")
    print("=" * 72)
    f["year"] = f["trade_date"].str[:4]
    yearly = f.groupby("year")["f_vol"].sum()
    for y, v in yearly.items():
        print(f"  {y}  {v:+.2%}")

    print(f"\n结果已保存：{SAVE_PATH}")


if __name__ == "__main__":
    main()
