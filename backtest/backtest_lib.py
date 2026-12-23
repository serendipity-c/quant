# -*- coding: utf-8 -*-
"""
回测通用模块：把「数据 -> 信号 -> 组合 -> 绩效」拆成可复用函数。

对应技能树第 15 项「工程化」：以后任何因子要做回测，只需传入因子列名，
复用这套流水线，不用重写代码。

分层说明：
    load_daily / load_membership        —— 数据层
    add_returns_and_beta                —— 数据层（算 return / future_return1 / beta）
    month_end_dates                     —— 信号层（调仓日历）
    build_rebalance_weights             —— 组合层（因子 -> 权重，含 beta 中性化）
    build_daily_weight_matrix 等        —— 组合层（权重展开成每日面板）
    evaluate                            —— 绩效层（净值 / 夏普 / 回撤 / 换手 / beta）
"""
import numpy as np
import pandas as pd

TRADING_DAYS = 252
ONE_WAY_FEE = 0.0005      # 万5 单边费率（含佣金+滑点）
QUANTILE_NUM = 5
MIN_STOCK_NUM = 30
BETA_WINDOW = 60          # beta 用过去 60 个交易日估算


# ---------------- 数据层 ----------------
def load_daily(path):
    """读取全部股票日行情，统一日期/代码格式，去重排序。"""
    df = pd.read_csv(path, dtype={"stock": str, "trade_date": str})
    df["trade_date"] = df["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8)
    df["stock"] = df["stock"].astype(str)
    return (
        df.sort_values(["stock", "trade_date"])
        .drop_duplicates(["stock", "trade_date"])
        .reset_index(drop=True)
    )


def load_membership(path):
    """读取每日 HS300 动态成员表，只保留日期和代码。"""
    df = pd.read_csv(path, dtype={"stock": str, "trade_date": str, "snapshot_date": str})
    df["trade_date"] = df["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8)
    df["stock"] = df["stock"].astype(str)
    return df[["trade_date", "stock"]]


def add_returns_and_beta(daily):
    """
    在【完整历史】上计算：
        return          = 当日收盘收益 close(t)/close(t-1) - 1
        future_return1  = 下一日收益（因子 t 收盘 -> 持有 t+1 日）
        mkt_return      = 每日等权市场收益（近似市场，进阶可换 cap-weighted）
        beta            = 每只股票滚动 60 日 beta = cov(r_i, r_m)/var(r_m)
    全部只用过去数据，无未来函数（PIT）。
    """
    daily = daily.copy()
    daily["return"] = daily.groupby("stock")["close"].pct_change(fill_method=None)
    daily["future_return1"] = daily.groupby("stock")["return"].shift(-1)
    daily["mkt_return"] = daily.groupby("trade_date")["return"].transform("mean")

    def rolling_beta(g):
        num = g["return"].rolling(BETA_WINDOW, min_periods=BETA_WINDOW).cov(g["mkt_return"])
        den = g["mkt_return"].rolling(BETA_WINDOW, min_periods=BETA_WINDOW).var()
        return num / den

    daily["beta"] = daily.groupby("stock", group_keys=False).apply(rolling_beta, include_groups=False)
    return daily


# ---------------- 信号层 ----------------
def month_end_dates(panel):
    """每个自然月最后一个交易日，作为调仓日。"""
    p = panel.copy()
    p["ym"] = p["trade_date"].str[:6]
    return set(p.groupby("ym")["trade_date"].max())


# ---------------- 组合层 ----------------
def build_rebalance_weights(panel, rebalance_dates, factor, beta_neutral=True):
    """
    月末截面：按因子分 5 组，做多最高组、做空最低组，组内等权。
    beta_neutral=True 时，做空腿总金额 = -K = -β̄_L/β̄_S，使组合 beta ≈ 0。
    返回 DataFrame: [trade_date, stock, weight]
    """
    records = []
    for date, group in panel.groupby("trade_date"):
        if date not in rebalance_dates:
            continue
        group = group.dropna(subset=[factor, "beta"]).copy()
        if len(group) < MIN_STOCK_NUM:
            continue
        if group[factor].nunique() < QUANTILE_NUM:
            continue

        group["q"] = pd.qcut(group[factor], q=QUANTILE_NUM, labels=False, duplicates="drop")
        long_leg = group[group["q"] == QUANTILE_NUM - 1]   # 因子最高组 -> 做多
        short_leg = group[group["q"] == 0]                 # 因子最低组 -> 做空
        if long_leg.empty or short_leg.empty:
            continue

        w_long = 1.0 / len(long_leg)
        if beta_neutral:
            beta_l = long_leg["beta"].mean()
            beta_s = short_leg["beta"].mean()
            if beta_l <= 0 or beta_s <= 0:
                continue
            k = beta_l / beta_s
        else:
            k = 1.0
        w_short = -k / len(short_leg)

        for s in long_leg["stock"]:
            records.append((date, s, w_long))
        for s in short_leg["stock"]:
            records.append((date, s, w_short))

    return pd.DataFrame(records, columns=["trade_date", "stock", "weight"])


def build_daily_weight_matrix(weight_df, all_dates):
    """把月末权重前向填充到每个交易日，得到 (日期 × 股票) 权重矩阵。"""
    mat = weight_df.pivot_table(index="trade_date", columns="stock", values="weight", fill_value=0.0)
    return mat.reindex(all_dates).ffill().fillna(0.0)


def build_daily_return_matrix(panel, index, columns):
    """把未来收益 future_return1 转成 (日期 × 股票) 矩阵，行列与权重对齐。"""
    mat = panel.pivot_table(index="trade_date", columns="stock", values="future_return1")
    return mat.reindex(index=index, columns=columns)


def compute_turnover(weight_mat):
    """双边换手率 = Σ|Δw|，只在调仓日有值。"""
    change = weight_mat.diff().fillna(weight_mat)
    return change.abs().sum(axis=1)


# ---------------- 绩效层 ----------------
def evaluate(weight_mat, return_mat, mkt_ret):
    """给定权重矩阵和收益矩阵，算净收益、净值、夏普、回撤、换手、实现的 beta。"""
    gross = (weight_mat * return_mat).sum(axis=1)
    turnover = compute_turnover(weight_mat)
    cost = turnover * ONE_WAY_FEE
    net = gross - cost

    nav = (1 + net).cumprod()
    n_days = len(nav)
    n_years = n_days / TRADING_DAYS

    annual_ret = nav.iloc[-1] ** (TRADING_DAYS / n_days) - 1
    annual_vol = net.std(ddof=1) * np.sqrt(TRADING_DAYS)
    sharpe = annual_ret / annual_vol
    drawdown = 1 - nav / nav.cummax()
    max_dd = drawdown.max()
    calmar = annual_ret / max_dd
    annualized_turnover = turnover.sum() / n_years

    # 实现的 beta：组合净收益对市场收益回归（同一 future_return1 窗口）
    both = pd.concat([net, mkt_ret], axis=1).dropna()
    cov = np.cov(both.iloc[:, 0], both.iloc[:, 1])
    realized_beta = cov[0, 1] / cov[1, 1]

    return {
        "nav": nav,
        "net": net,
        "annual_ret": annual_ret,
        "annual_vol": annual_vol,
        "sharpe": sharpe,
        "max_dd": max_dd,
        "calmar": calmar,
        "annualized_turnover": annualized_turnover,
        "annualized_cost": annualized_turnover * ONE_WAY_FEE,
        "realized_beta": realized_beta,
    }
