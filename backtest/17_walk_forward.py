# -*- coding: utf-8 -*-
"""
模块④ 第4课：ML 因子的 walk-forward 交叉验证

目的：
    单次切分（2015~2023 训练 → 2024~2026 测试）只给一个数字，不够稳。
    这里做滚动 walk-forward：逐年重训，只用「过去」预测「未来」，
    把 2020~2026 的样本外预测拼起来，重新评估 IC 和回测，让结果更可信。

关键纪律：
    - 每一年：训练集 = 该年之前的所有数据；测试集 = 该年本身（绝不回看）
    - 缺失值填充器也只在训练集上 fit，防泄漏

运行：python backtest/17_walk_forward.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer

import backtest_lib as lib

BASE_DIR = Path("data/hs300_2015_2024")
PANEL_PATH = Path("factor_library/ml_feature_panel.csv")

# 测试年（每年单独预测）
TEST_YEARS = ["2020", "2021", "2022", "2023", "2024", "2025", "2026"]


def daily_rank_ic(df, pred_col, label_col):
    tmp = df[["trade_date", pred_col, label_col]].dropna()
    ics = []
    for date, g in tmp.groupby("trade_date"):
        if len(g) < 30 or g[pred_col].nunique() < 2 or g[label_col].nunique() < 2:
            continue
        ic, _ = spearmanr(g[pred_col], g[label_col])
        if not np.isnan(ic):
            ics.append(ic)
    return float(np.mean(ics)) if ics else np.nan


def main():
    panel = pd.read_csv(PANEL_PATH, dtype={"stock": str, "trade_date": str})

    daily = lib.add_returns_and_beta(
        pd.concat([lib.load_daily(BASE_DIR / "hs300_daily_all_stocks.csv"),
                   lib.load_daily(BASE_DIR / "hs300_daily_2026.csv")],
                  ignore_index=True).drop_duplicates(["stock", "trade_date"])
    )
    daily["future_return5"] = daily.groupby("stock")["close"].transform(lambda s: s.shift(-5) / s - 1)

    panel = panel.merge(
        daily[["stock", "trade_date", "beta", "future_return5"]],
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    )
    factor_cols = [c for c in panel.columns if c.startswith("F")]

    # ---- walk-forward 逐年预测 ----
    all_preds = []
    for i, y in enumerate(TEST_YEARS):
        y_start = y + "0101"
        y_end = str(int(y) + 1) + "0101" if y != "2026" else "20260701"
        train = panel[panel["trade_date"] < y_start].dropna(subset=["future_return5"])
        test = panel[(panel["trade_date"] >= y_start) & (panel["trade_date"] < y_end)].copy()
        if test.empty:
            continue

        imputer = SimpleImputer(strategy="median")
        X_train = imputer.fit_transform(train[factor_cols])
        X_test = imputer.transform(test[factor_cols])
        y_train = train["future_return5"].values

        ml = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_depth=6, random_state=42)
        ml.fit(X_train, y_train)
        test["pred"] = ml.predict(X_test)
        all_preds.append(test[["trade_date", "stock", "pred", "future_return5", "future_return1", "beta"]])
        print(f"  [{y}] 训练 {len(train)} 行 → 预测 {len(test)} 行")

    oos = pd.concat(all_preds, ignore_index=True)

    # ---- 1. 样本外 IC（逐年 + 合并）----
    print("\n" + "=" * 66)
    print("walk-forward 样本外 Rank IC（逐年）")
    print("=" * 66)
    oos["year"] = oos["trade_date"].str[:4]
    for y in TEST_YEARS:
        sub = oos[oos["year"] == y]
        if not sub.empty:
            ic = daily_rank_ic(sub, "pred", "future_return5")
            print(f"  {y}  IC = {ic:+.4f}")
    pooled_ic = daily_rank_ic(oos, "pred", "future_return5")
    print("-" * 66)
    print(f"  合并样本外 IC = {pooled_ic:+.4f}   （单次切分是 0.0552）")

    # ---- 2. 样本外回测（2020~2026）----
    oos = oos.dropna(subset=["future_return1"]).copy()
    all_dates = sorted(oos["trade_date"].unique())
    rebalance_dates = lib.month_end_dates(oos)
    mkt_ret = oos.pivot_table(index="trade_date", columns="stock", values="future_return1").mean(axis=1)

    w = lib.build_rebalance_weights(oos, rebalance_dates, "pred", beta_neutral=True)
    wm = lib.build_daily_weight_matrix(w, all_dates)
    rm = lib.build_daily_return_matrix(oos, wm.index, wm.columns)
    m = lib.evaluate(wm, rm, mkt_ret)

    print("\n" + "=" * 66)
    print("walk-forward 样本外回测（2020~2026.06，beta 中性多空）")
    print("=" * 66)
    print(f"  年化收益 : {m['annual_ret']:.2%}")
    print(f"  夏普     : {m['sharpe']:.2f}")
    print(f"  最大回撤 : {m['max_dd']:.2%}")
    print(f"  实现的β  : {m['realized_beta']:.3f}")
    print("-" * 66)
    print(f"  对比：单次切分样本外夏普 = 0.21，传统 3 因子 = -0.49")


if __name__ == "__main__":
    main()
