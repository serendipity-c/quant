# -*- coding: utf-8 -*-
"""
模块① 第3课：return_stability 多空组合的 beta 中性化

目的：
    第2课发现「低波动多空」其实扛着约 -0.47 的市场 beta（做多低波动=做多低beta、
    做空高波动=做空高beta）。本课把这个 beta 对冲掉，看剥离 beta 后纯 alpha 还剩多少。

原理：
    1. 个股 beta = cov(r_i, r_m) / var(r_m)，衡量个股对市场的敏感度。
    2. 组合 beta = Σ w_i × β_i。做多低波动+做空高波动 → 净做空 beta。
    3. 中性化：让「做多腿总 beta」=「做空腿总 beta」。
         做多 $1 股票，平均 beta = β̄_L  ->  做多腿敞口 = 1 × β̄_L
         做空 $K 股票，平均 beta = β̄_S  ->  做空腿敞口 = K × β̄_S
         令 1×β̄_L = K×β̄_S  ->  K = β̄_L / β̄_S
       高波动股 beta 更大（β̄_S > β̄_L），所以 K < 1：做空更少的钱。

本脚本同时回测两个版本并对比：
    A. 等额多空（做多 +1、做空 -1）—— 第2课的旧版本，带负 beta
    B. beta 中性（做多 +1、做空 -K）—— 本课的新版本，beta ≈ 0

运行：python backtest/02_return_stability_beta_neutral.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------- 参数 ----------------
PANEL_PATH = Path("research_results/return_stability_10y_dynamic_panel.csv")
FACTOR = "return_stability_factor"
RETURN_COL = "future_return1"   # 因子 t 收盘 -> 持有 t+1 日的收益

QUANTILE_NUM = 5
ONE_WAY_FEE = 0.0005            # 万5 单边费率
MIN_STOCK_NUM = 30
TRADING_DAYS = 252
BETA_WINDOW = 60                # 用过去 60 个交易日估算 beta

SAVE_PATH = Path("backtest/return_stability_beta_neutral_compare.csv")


# ---------------- 1. 读数据 ----------------
def load_panel(path):
    df = pd.read_csv(path, dtype={"stock": str, "trade_date": str})
    df = df.sort_values(["trade_date", "stock"]).reset_index(drop=True)
    return df


# ---------------- 2. 估算每只股票的 beta（滚动 60 日，PIT 无未来函数）----------------
def add_beta(df):
    df = df.copy()
    # 等权市场日收益（近似市场；进阶可换 cap-weighted 沪深300）
    df["mkt_return"] = df.groupby("trade_date")["return"].transform("mean")

    def rolling_beta(g):
        num = g["return"].rolling(BETA_WINDOW, min_periods=BETA_WINDOW).cov(g["mkt_return"])
        den = g["mkt_return"].rolling(BETA_WINDOW, min_periods=BETA_WINDOW).var()
        return num / den

    df["beta"] = df.groupby("stock", group_keys=False).apply(rolling_beta, include_groups=False)
    return df


# ---------------- 3. 找月末调仓日 ----------------
def month_end_dates(df):
    df = df.copy()
    df["ym"] = df["trade_date"].str[:6]
    return set(df.groupby("ym")["trade_date"].max())


# ---------------- 4. 生成权重（两种模式）----------------
def build_rebalance_weights(df, rebalance_dates, beta_neutral=False):
    """
    月末截面分 5 组，做多因子最高组、做空因子最低组，组内等权。
    beta_neutral=False: 做空腿总权重 = -1（等额多空）
    beta_neutral=True : 做空腿总权重 = -K = -β̄_L/β̄_S（beta 中性）
    """
    records = []
    for date, group in df.groupby("trade_date"):
        if date not in rebalance_dates:
            continue
        group = group.dropna(subset=[FACTOR, "beta"]).copy()
        if len(group) < MIN_STOCK_NUM:
            continue
        if group[FACTOR].nunique() < QUANTILE_NUM:
            continue

        group["q"] = pd.qcut(group[FACTOR], q=QUANTILE_NUM, labels=False, duplicates="drop")
        long_leg = group[group["q"] == QUANTILE_NUM - 1]  # 因子最高组 -> 做多
        short_leg = group[group["q"] == 0]                # 因子最低组 -> 做空
        if long_leg.empty or short_leg.empty:
            continue

        w_long = 1.0 / len(long_leg)

        if beta_neutral:
            beta_l = long_leg["beta"].mean()
            beta_s = short_leg["beta"].mean()
            if beta_l <= 0 or beta_s <= 0:
                continue           # 无法中性化（异常 beta），跳过该截面
            k = beta_l / beta_s    # 做空腿总权重
        else:
            k = 1.0

        w_short = -k / len(short_leg)
        for s in long_leg["stock"]:
            records.append((date, s, w_long))
        for s in short_leg["stock"]:
            records.append((date, s, w_short))

    return pd.DataFrame(records, columns=["trade_date", "stock", "weight"])


# ---------------- 5. 权重/收益矩阵 ----------------
def build_daily_weight_matrix(weight_df, all_dates):
    mat = weight_df.pivot_table(index="trade_date", columns="stock", values="weight", fill_value=0.0)
    return mat.reindex(all_dates).ffill().fillna(0.0)


def build_daily_return_matrix(df, index, columns):
    mat = df.pivot_table(index="trade_date", columns="stock", values=RETURN_COL)
    return mat.reindex(index=index, columns=columns)


def compute_turnover(weight_mat):
    change = weight_mat.diff().fillna(weight_mat)
    return change.abs().sum(axis=1)


# ---------------- 6. 绩效指标 ----------------
def evaluate(weight_mat, return_mat, mkt_ret):
    gross_ret = (weight_mat * return_mat).sum(axis=1)
    turnover = compute_turnover(weight_mat)
    cost = turnover * ONE_WAY_FEE
    net_ret = gross_ret - cost

    nav = (1 + net_ret).cumprod()
    n_days = len(nav)
    n_years = n_days / TRADING_DAYS

    annual_ret = nav.iloc[-1] ** (TRADING_DAYS / n_days) - 1
    annual_vol = net_ret.std(ddof=1) * np.sqrt(TRADING_DAYS)
    sharpe = annual_ret / annual_vol
    drawdown = 1 - nav / nav.cummax()
    max_dd = drawdown.max()
    calmar = annual_ret / max_dd
    annualized_turnover = turnover.sum() / n_years

    # 实现的 beta：把组合日收益对市场日收益回归（都用 future_return1 同一窗口）
    both = pd.concat([net_ret, mkt_ret], axis=1).dropna()
    cov = np.cov(both.iloc[:, 0], both.iloc[:, 1])
    realized_beta = cov[0, 1] / cov[1, 1]

    return {
        "nav": nav,
        "net_ret": net_ret,
        "annual_ret": annual_ret,
        "annual_vol": annual_vol,
        "sharpe": sharpe,
        "max_dd": max_dd,
        "calmar": calmar,
        "annualized_turnover": annualized_turnover,
        "annualized_cost": annualized_turnover * ONE_WAY_FEE,
        "realized_beta": realized_beta,
    }


# ---------------- 主流程 ----------------
def main():
    df = add_beta(load_panel(PANEL_PATH))
    rebalance_dates = month_end_dates(df)
    all_dates = sorted(df["trade_date"].unique())

    # 市场收益（全市场等权，future_return1 窗口，与组合收益同窗口对齐）
    mkt_ret = df.pivot_table(index="trade_date", columns="stock", values=RETURN_COL).mean(axis=1)

    results = {}
    for mode in [False, True]:
        weight_df = build_rebalance_weights(df, rebalance_dates, beta_neutral=mode)
        weight_mat = build_daily_weight_matrix(weight_df, all_dates)
        return_mat = build_daily_return_matrix(df, weight_mat.index, weight_mat.columns)
        results[mode] = evaluate(weight_mat, return_mat, mkt_ret)

    # ---- 打印对比 ----
    print("=" * 66)
    print("return_stability 多空组合：等额多空 vs beta 中性")
    print("=" * 66)
    header = f"{'指标':<16}{'等额多空':>16}{'beta中性':>16}"
    print(header)
    print("-" * 66)

    def row(name, key, fmt="{:.2%}"):
        a = fmt.format(results[False][key])
        b = fmt.format(results[True][key])
        print(f"{name:<16}{a:>16}{b:>16}")

    row("年化收益(净)", "annual_ret")
    row("年化波动", "annual_vol")
    row("夏普比率", "sharpe", "{:.2f}")
    row("最大回撤", "max_dd")
    row("卡玛比率", "calmar", "{:.2f}")
    row("年化换手率", "annualized_turnover", "{:.2f}")
    row("年化成本", "annualized_cost")
    row("实现的 beta", "realized_beta", "{:.3f}")

    print("-" * 66)
    print("解读：beta 中性化后，'实现的 beta' 应接近 0，")
    print("      剩下的收益/波动才是剥离市场涨跌后的纯 alpha。")

    # ---- 保存两条净值曲线 ----
    out = pd.DataFrame(
        {
            "trade_date": all_dates,
            "nav_dollar_neutral": results[False]["nav"].values,
            "nav_beta_neutral": results[True]["nav"].values,
        }
    )
    out.to_csv(SAVE_PATH, index=False, encoding="utf-8-sig")
    print(f"\n对比净值已保存：{SAVE_PATH}")


if __name__ == "__main__":
    main()
