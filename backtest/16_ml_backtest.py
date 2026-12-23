# -*- coding: utf-8 -*-
"""
模块④ 第3课：ML 因子的样本外回测

目的：
    上一步 ML 因子的 OOS IC=0.055 有增量。本脚本把它做成多空组合回测，
    看「ML 预测」能不能真的变成钱，并对比传统多因子（OOS 夏普 -0.49）。

关键纪律：
    - 模型只在 2015~2023 训练，2024~2026 只预测、不回看（防泄漏）
    - 回测只在样本外（2024~2026）做，避免样本内自欺

运行：python backtest/16_ml_backtest.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer

import backtest_lib as lib

BASE_DIR = Path("data/hs300_2015_2024")
PANEL_PATH = Path("factor_library/ml_feature_panel.csv")

TRAIN_START, TRAIN_END = "20150101", "20231231"
TEST_START, TEST_END = "20240101", "20260630"


def main():
    # ---- 1. 数据：特征面板 + beta + future_return5 ----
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

    # ---- 2. 训练（2015~2023）→ 预测（2024~2026）----
    train = panel[(panel["trade_date"] >= TRAIN_START) & (panel["trade_date"] <= TRAIN_END)].dropna(subset=["future_return5"])
    test = panel[(panel["trade_date"] >= TEST_START) & (panel["trade_date"] <= TEST_END)].copy()

    imputer = SimpleImputer(strategy="median")
    X_train = imputer.fit_transform(train[factor_cols])
    X_test = imputer.transform(test[factor_cols])
    y_train = train["future_return5"].values

    ml = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_depth=6, random_state=42)
    ml.fit(X_train, y_train)
    test["pred"] = ml.predict(X_test)

    # ---- 3. 样本外回测（2024~2026，beta 中性多空，月频）----
    oos = test.dropna(subset=["future_return1"]).copy()
    all_dates = sorted(oos["trade_date"].unique())
    rebalance_dates = lib.month_end_dates(oos)
    mkt_ret = oos.pivot_table(index="trade_date", columns="stock", values="future_return1").mean(axis=1)

    weight_df = lib.build_rebalance_weights(oos, rebalance_dates, "pred", beta_neutral=True)
    weight_mat = lib.build_daily_weight_matrix(weight_df, all_dates)
    return_mat = lib.build_daily_return_matrix(oos, weight_mat.index, weight_mat.columns)
    m = lib.evaluate(weight_mat, return_mat, mkt_ret)

    # ---- 4. 逐年拆解 ----
    def annual(series):
        s = pd.Series(series.values, index=series.index)
        return (1 + s).groupby(s.index.str[:4]).prod() - 1

    print("=" * 70)
    print("ML 因子 样本外回测（2024~2026.06，beta 中性多空）")
    print("=" * 70)
    print(f"年化收益(净) : {m['annual_ret']:.2%}")
    print(f"年化波动     : {m['annual_vol']:.2%}")
    print(f"夏普比率     : {m['sharpe']:.2f}")
    print(f"最大回撤     : {m['max_dd']:.2%}")
    print(f"年化换手率   : {m['annualized_turnover']:.2f} 倍")
    print(f"实现的 beta  : {m['realized_beta']:.3f}")
    print("-" * 70)
    print("逐年收益：")
    for y, v in annual(m["net"]).items():
        print(f"  {y}  {v:+.2%}")
    print("-" * 70)
    print("对比：传统 3 因子合成 样本外夏普 = -0.49")
    print(f"      ML 因子        样本外夏普 = {m['sharpe']:.2f}")


if __name__ == "__main__":
    main()
