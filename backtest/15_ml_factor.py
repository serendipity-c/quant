# -*- coding: utf-8 -*-
"""
模块④ 第2课：ML 因子（截面收益预测）

目的：
    用 30 个因子做特征，预测股票未来 5 日收益，得到「ML 预测值」作为新因子。
    关键对比：ML（HistGradientBoosting）vs 线性基线（Ridge），
    看 ML 的非线性能否带来增量。

防过拟合（时间序列切分，不随机打乱）：
    训练 2015~2023  →  测试 2024~2026.06（完全未参与训练）

运行：python backtest/15_ml_factor.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.impute import SimpleImputer

import backtest_lib as lib

BASE_DIR = Path("data/hs300_2015_2024")
PANEL_PATH = Path("factor_library/ml_feature_panel.csv")

TRAIN_START, TRAIN_END = "20150101", "20231231"
TEST_START, TEST_END = "20240101", "20260630"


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
    # ---- 1. 加载特征面板 + 补 future_return5 ----
    panel = pd.read_csv(PANEL_PATH, dtype={"stock": str, "trade_date": str})

    daily = lib.load_daily(BASE_DIR / "hs300_daily_all_stocks.csv")
    daily2 = lib.load_daily(BASE_DIR / "hs300_daily_2026.csv")
    daily = pd.concat([daily, daily2], ignore_index=True).drop_duplicates(["stock", "trade_date"])
    daily["future_return5"] = daily.groupby("stock")["close"].transform(lambda s: s.shift(-5) / s - 1)

    panel = panel.merge(
        daily[["stock", "trade_date", "future_return5"]],
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    )

    factor_cols = [c for c in panel.columns if c.startswith("F")]
    print(f"特征数量：{len(factor_cols)} 个因子")

    # ---- 2. 时序切分 + 去 NaN label ----
    train = panel[(panel["trade_date"] >= TRAIN_START) & (panel["trade_date"] <= TRAIN_END)].copy()
    test = panel[(panel["trade_date"] >= TEST_START) & (panel["trade_date"] <= TEST_END)].copy()
    # 去掉 label 为 NaN 的行（每只股票最后 5 天没有未来 5 日收益）
    train = train.dropna(subset=["future_return5"]).copy()
    test = test.dropna(subset=["future_return5"]).copy()
    print(f"训练集：{len(train)} 行（2015~2023），测试集：{len(test)} 行（2024~2026.06）")

    # 缺失值：统一用中位数填充（两个模型看同样的数据，公平对比）
    imputer = SimpleImputer(strategy="median")
    X_train = imputer.fit_transform(train[factor_cols])
    X_test = imputer.transform(test[factor_cols])
    y_train = train["future_return5"].values
    y_test = test["future_return5"].values

    # ---- 3. ML 模型 ----
    ml = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_depth=6, random_state=42)
    ml.fit(X_train, y_train)
    test["pred_ml"] = ml.predict(X_test)
    train["pred_ml"] = ml.predict(X_train)

    # ---- 4. 线性基线 ----
    lin = Ridge(alpha=1.0)
    lin.fit(X_train, y_train)
    test["pred_lin"] = lin.predict(X_test)
    train["pred_lin"] = lin.predict(X_train)

    # ---- 5. 评估（Rank IC）----
    ml_ic_in = daily_rank_ic(train, "pred_ml", "future_return5")
    ml_ic_oos = daily_rank_ic(test, "pred_ml", "future_return5")
    lin_ic_in = daily_rank_ic(train, "pred_lin", "future_return5")
    lin_ic_oos = daily_rank_ic(test, "pred_lin", "future_return5")

    print("\n" + "=" * 66)
    print("ML 因子 vs 线性基线（Rank IC，vs future_return5）")
    print("=" * 66)
    print(f"{'模型':<20}{'样本内IC':>12}{'样本外IC':>12}")
    print("-" * 66)
    print(f"{'线性(Ridge)':<20}{lin_ic_in:>12.4f}{lin_ic_oos:>12.4f}")
    print(f"{'ML(GradientBoost)':<20}{ml_ic_in:>12.4f}{ml_ic_oos:>12.4f}")
    print("-" * 66)
    print("读表：")
    print("  - 样本外IC 才是关键（样本内IC必然虚高，因为模型见过这些数据）")
    print("  - 若 ML 样本外IC > 线性，说明非线性真的有用；否则 ML 没有增量")


if __name__ == "__main__":
    main()
