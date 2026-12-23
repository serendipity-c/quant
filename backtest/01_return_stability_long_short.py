# -*- coding: utf-8 -*-
"""
模块① 第2课：return_stability 因子的多空组合回测（月频再平衡）

目的：
    把「因子值」翻译成「每天持仓权重」，逐日算组合盈亏、累加成净值，
    并量化换手率 / 交易成本 / 最大回撤 / 夏普，回答「因子能不能变成钱」。

本脚本对应的 5 个设计决策（第2课）：
    1. 调仓频率 = 月频（每个自然月最后一个交易日）
    2. 持仓方向 = 多空（做多因子最高组、做空因子最低组，市场中性）
    3. 分组加权 = 5 分组、组内等权（多空两腿总权重各 +1 / -1）
    4. 成本模型 = 双边换手率 × 单边费率（万5 = 0.0005）
    5. 收益计价 = future_return1（close-to-close，因子 t 收盘后持有 t+1 日）

    ⚠ 收益计价说明：
      future_return1 = close(t+1)/close(t) - 1，隐式假设「t 收盘建仓」。
      更严格的做法是「t+1 开盘建仓」（脚本22已用过 open-to-open），
      进阶版会补上对比。

运行：python backtest/01_return_stability_long_short.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------- 参数 ----------------
PANEL_PATH = Path("research_results/return_stability_10y_dynamic_panel.csv")
FACTOR = "return_stability_factor"
RETURN_COL = "future_return1"

QUANTILE_NUM = 5
ONE_WAY_FEE = 0.0005  # 万5 单边费率（含佣金+滑点）
MIN_STOCK_NUM = 30
TRADING_DAYS = 252

SAVE_NAV_PATH = Path("backtest/return_stability_ls_nav.csv")
SAVE_SUMMARY_PATH = Path("backtest/return_stability_ls_summary.csv")


# ---------------- 1. 读数据 ----------------
def load_panel(path):
    df = pd.read_csv(path, dtype={"stock": str, "trade_date": str})
    df = df.sort_values(["trade_date", "stock"]).reset_index(drop=True)
    return df


# ---------------- 2. 找月末调仓日 ----------------
def month_end_dates(df):
    """每个自然月的最后一个交易日，作为调仓日。"""
    df = df.copy()
    df["ym"] = df["trade_date"].str[:6]  # 年月，如 "201501"
    return set(df.groupby("ym")["trade_date"].max())


# ---------------- 3. 月末截面：分组并生成权重 ----------------
def build_rebalance_weights(df, rebalance_dates):
    """
    在每个月末截面：
      - 按因子分 5 组（qcut）
      - 做多 TOP_Q 组、做空 BOTTOM_Q 组，组内等权
    返回 DataFrame: [trade_date, stock, weight]
    """
    records = []
    for date, group in df.groupby("trade_date"):
        if date not in rebalance_dates:
            continue

        group = group.dropna(subset=[FACTOR]).copy()
        if len(group) < MIN_STOCK_NUM:
            continue
        if group[FACTOR].nunique() < QUANTILE_NUM:
            continue

        # qcut 把股票按因子值切成 5 组，labels=False 得到 0..4。
        # ⚠ 方向：q=0 是因子值【最低】组，q=4 是因子值【最高】组。
        group["q"] = pd.qcut(
            group[FACTOR],
            q=QUANTILE_NUM,
            labels=False,
            duplicates="drop",
        )

        # return_stability 因子值越高 = 波动率越低，且历史 IC 为正
        # （低波动股票未来收益更高），因此做多因子最高组、做空因子最低组。
        long_leg = group[group["q"] == QUANTILE_NUM - 1]  # 因子最高组 -> 做多
        short_leg = group[group["q"] == 0]                # 因子最低组 -> 做空
        if long_leg.empty or short_leg.empty:
            continue

        w_long = 1.0 / len(long_leg)     # 做多腿总权重 +1
        w_short = -1.0 / len(short_leg)  # 做空腿总权重 -1
        for stock in long_leg["stock"]:
            records.append((date, stock, w_long))
        for stock in short_leg["stock"]:
            records.append((date, stock, w_short))

    return pd.DataFrame(records, columns=["trade_date", "stock", "weight"])


# ---------------- 4. 权重展开为每日面板 ----------------
def build_daily_weight_matrix(weight_df, all_dates):
    """
    月末的权重只在调仓日存在，其余日子没有。
    这里把它前向填充到每个交易日，得到 (日期 × 股票) 的权重矩阵。
    非持仓股票权重为 0。
    """
    mat = weight_df.pivot_table(
        index="trade_date",
        columns="stock",
        values="weight",
        fill_value=0.0,
    )
    # 重索引到全部交易日，前向填充（调仓间隔内权重不变），
    # 最早调仓日之前的日期权重为 0。
    mat = mat.reindex(all_dates).ffill().fillna(0.0)
    return mat


def build_daily_return_matrix(df, index, columns):
    """把未来收益 future_return1 转成 (日期 × 股票) 矩阵，行列与权重矩阵对齐。"""
    mat = df.pivot_table(
        index="trade_date",
        columns="stock",
        values=RETURN_COL,
    )
    return mat.reindex(index=index, columns=columns)


# ---------------- 5. 组合收益 / 换手 / 成本 ----------------
def compute_returns(weight_mat, return_mat):
    """逐日组合毛收益 = Σ(权重 × 当日个股收益)"""
    return (weight_mat * return_mat).sum(axis=1)


def compute_turnover(weight_mat):
    """
    双边换手率 = Σ|Δw|。
    只在调仓日有值，其余日为 0。
    首行 diff 为 NaN，用 fillna(weight_mat) 表示「从空仓建仓」。
    """
    change = weight_mat.diff().fillna(weight_mat)
    return change.abs().sum(axis=1)


# ---------------- 6. 绩效指标 ----------------
def compute_metrics(net_ret, gross_ret, turnover):
    nav_net = (1 + net_ret).cumprod()
    nav_gross = (1 + gross_ret).cumprod()

    n_days = len(nav_net)
    n_years = n_days / TRADING_DAYS

    annual_ret = nav_net.iloc[-1] ** (TRADING_DAYS / n_days) - 1
    annual_vol = net_ret.std(ddof=1) * np.sqrt(TRADING_DAYS)
    sharpe = annual_ret / annual_vol

    drawdown = 1 - nav_net / nav_net.cummax()
    max_dd = drawdown.max()
    calmar = annual_ret / max_dd

    # 换手率：全期总换手 / 年数 = 年化双边换手
    annualized_turnover = turnover.sum() / n_years

    return {
        "nav_net": nav_net,
        "nav_gross": nav_gross,
        "n_days": n_days,
        "n_years": n_years,
        "annual_ret": annual_ret,
        "annual_vol": annual_vol,
        "sharpe": sharpe,
        "max_dd": max_dd,
        "calmar": calmar,
        "annualized_turnover": annualized_turnover,
    }


# ---------------- 主流程 ----------------
def main():
    df = load_panel(PANEL_PATH)

    rebalance_dates = month_end_dates(df)
    weight_df = build_rebalance_weights(df, rebalance_dates)

    all_dates = sorted(df["trade_date"].unique())
    weight_mat = build_daily_weight_matrix(weight_df, all_dates)
    return_mat = build_daily_return_matrix(df, weight_mat.index, weight_mat.columns)

    gross_ret = compute_returns(weight_mat, return_mat)
    turnover = compute_turnover(weight_mat)
    cost = turnover * ONE_WAY_FEE
    net_ret = gross_ret - cost

    m = compute_metrics(net_ret, gross_ret, turnover)

    # ---- 打印结果 ----
    print("=" * 60)
    print("return_stability 多空组合回测（月频再平衡）")
    print("=" * 60)
    print(f"回测区间交易日数 : {m['n_days']} 天（约 {m['n_years']:.1f} 年）")
    print(f"调仓次数         : {len(weight_df['trade_date'].unique())} 次（月末）")
    print(f"年化收益(净)     : {m['annual_ret']:.2%}")
    print(f"年化波动         : {m['annual_vol']:.2%}")
    print(f"夏普比率         : {m['sharpe']:.2f}")
    print(f"最大回撤         : {m['max_dd']:.2%}")
    print(f"卡玛比率         : {m['calmar']:.2f}")
    print(f"年化双边换手率   : {m['annualized_turnover']:.2f} 倍")
    print(f"年化交易成本     : {m['annualized_turnover'] * ONE_WAY_FEE:.2%}")
    print("-" * 60)
    # 成本拖累 = 毛收益与净收益的差
    annual_ret_gross = m["nav_gross"].iloc[-1] ** (TRADING_DAYS / m["n_days"]) - 1
    print(f"年化收益(毛)     : {annual_ret_gross:.2%}")
    print(f"成本拖累         : {annual_ret_gross - m['annual_ret']:.2%}")

    # ---- 保存 ----
    nav_out = pd.DataFrame(
        {
            "trade_date": weight_mat.index,
            "nav_gross": m["nav_gross"].values,
            "nav_net": m["nav_net"].values,
            "turnover": turnover.values,
        }
    )
    nav_out.to_csv(SAVE_NAV_PATH, index=False, encoding="utf-8-sig")

    summary = pd.DataFrame(
        [
            {
                "annual_ret": m["annual_ret"],
                "annual_vol": m["annual_vol"],
                "sharpe": m["sharpe"],
                "max_dd": m["max_dd"],
                "calmar": m["calmar"],
                "annualized_turnover": m["annualized_turnover"],
                "annualized_cost": m["annualized_turnover"] * ONE_WAY_FEE,
            }
        ]
    )
    summary.to_csv(SAVE_SUMMARY_PATH, index=False, encoding="utf-8-sig")

    print("-" * 60)
    print(f"净值曲线已保存   : {SAVE_NAV_PATH}")
    print(f"汇总指标已保存   : {SAVE_SUMMARY_PATH}")


if __name__ == "__main__":
    main()
