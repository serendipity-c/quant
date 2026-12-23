# -*- coding: utf-8 -*-
"""主力连续序列的重建与换月调整。

背景（第一阶段数据检查的结论）：
  文件里的 T00.CFE 是「近月连续」——始终映射最近的季月合约，直到旧合约摘牌才切换。
  临近到期月近月合约流动性枯竭（出现整日零成交），直接用它回测不现实。
  中金所国债期货同时挂牌 3 个季月合约，T00/T01/T02 三档恰好全覆盖，
  因此可用三档并集重建「每日持仓量最大」的常规主力连续，并在换月日做比例后复权。

换月调整原理（比例后复权）：
  设换月日 t 主力由旧合约切到新合约，累计调整系数
      F(t) = F(t-1) × close_old(t-1) / close_new(t-1)
  复权价 A(t) = raw(t) × F(t)。这样 A 的日收益在换月日恰好等于
  「新合约当日收益 close_new(t)/close_new(t-1)-1」，即真实持有新合约的可得收益，
  换月造成的价格水平迁移（新旧合约价差）不会混入收益。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

PRICE_FIELDS = ["open", "high", "low", "close", "settle", "pre_settle"]


def union_contracts(blocks: list[pd.DataFrame]) -> pd.DataFrame:
    """把 T00/T01/T02 三档行情并成 (date, code) 长表，覆盖当日全部挂牌合约。

    trade_hiscode 的零星缺失（如导出最后一天）按块内前值填充；
    同一 (date, code) 若重复，保留成交量大的一条并计数（不应发生，属数据异常）。
    """
    rows = []
    for b in blocks:
        v = b.dropna(subset=["close"]).copy()
        v["code"] = v["trade_hiscode"].ffill()
        v = v.dropna(subset=["code"])
        rows.append(v)
    u = pd.concat(rows).reset_index()
    dup_mask = u.duplicated(subset=["date", "code"], keep=False)
    if dup_mask.any():
        u = (u.sort_values("volume", ascending=False)
               .drop_duplicates(subset=["date", "code"], keep="first"))
    return u.set_index(["date", "code"]).sort_index()


def build_main_continuous(
    data: dict[str, pd.DataFrame],
    product: str = "T",
    criterion: str = "oi",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """重建主力连续序列。

    参数
    ----
    data      : parse_wind_daily 的输出
    product   : 品种前缀，如 "T"（自动排除 TF/TS/TL 开头的干扰）
    criterion : 主力判定，"oi"（持仓量最大，默认，更稳定）或 "volume"（成交量最大）

    返回
    ----
    (main_df, rolls, union)
    main_df : 日期索引的主力日行情，含 main_code 与复权价格列 adj_*
    rolls   : 换月明细表（换月日、旧/新合约、调整系数、原始跳价、同合约真实收益）
    union   : (date, code) 长表，供核对
    """
    if criterion not in ("oi", "volume"):
        raise ValueError(f"criterion 只支持 'oi' 或 'volume'，收到 {criterion!r}")
    blocks = [data[f"{product}{i:02d}.CFE"] for i in range(3)]
    u = union_contracts(blocks)

    wide_crit = u.reset_index().pivot_table(index="date", columns="code", values=criterion)
    main_code = wide_crit.idxmax(axis=1)  # 每日 criterion 最大的合约

    flat = u.reset_index()
    sel = flat[flat["code"] == flat["date"].map(main_code)]
    main_df = sel.set_index("date").sort_index()
    main_df = main_df.rename(columns={"code": "main_code"})

    wide_close = u.reset_index().pivot_table(index="date", columns="code", values="close")

    # ---- 比例后复权 ----
    switch_mask = main_code.ne(main_code.shift()) & main_code.shift().notna()
    switch_dates = main_code.index[switch_mask]
    factor = 1.0
    cum = {}
    roll_rows = []
    prev_day = None
    for d in main_df.index:
        if d in switch_dates and prev_day is not None:
            old, new = main_code.shift().loc[d], main_code.loc[d]
            c_old_prev = wide_close.loc[prev_day, old]
            c_new_prev = wide_close.loc[prev_day, new]
            if pd.isna(c_old_prev) or pd.isna(c_new_prev) or c_new_prev == 0:
                raise ValueError(
                    f"换月日 {d:%Y-%m-%d}（{old}→{new}）缺少前一交易日收盘价，无法复权，请检查数据"
                )
            ratio = float(c_old_prev) / float(c_new_prev)
            factor *= ratio
            roll_rows.append(
                {
                    "换月日": d.strftime("%Y-%m-%d"),
                    "旧合约": old,
                    "新合约": new,
                    "调整系数": ratio,
                    "原始跳价": wide_close.loc[d, new] / c_old_prev - 1,
                    "同合约真实收益": wide_close.loc[d, new] / c_new_prev - 1,
                }
            )
        cum[d] = factor
        prev_day = d

    adj_factor = pd.Series(cum)
    for f in PRICE_FIELDS:
        main_df[f"adj_{f}"] = main_df[f] * adj_factor
    rolls = pd.DataFrame(roll_rows)
    return main_df, rolls, u


def validate_adjusted_returns(main_df: pd.DataFrame, rolls: pd.DataFrame) -> float:
    """自检复权正确性，返回最大绝对偏差（bp）。

    检查两部分：
      1) 非换月日：adj_close 日收益应等于原始 close 日收益（系数不变，比例关系保持）；
      2) 换月日：adj_close 日收益应等于 rolls 中记录的「同合约真实收益」。
    """
    r_adj = main_df["adj_close"].pct_change()
    codes = main_df["main_code"]
    same = codes == codes.shift(1)
    dev = (r_adj[same] - main_df["close"].pct_change()[same]).abs().max()
    for _, row in rolls.iterrows():
        d = pd.Timestamp(row["换月日"])
        dev = max(dev, abs(r_adj.loc[d] - row["同合约真实收益"]))
    return float(dev * 1e4) if pd.notna(dev) else 0.0
