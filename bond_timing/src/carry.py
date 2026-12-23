# -*- coding: utf-8 -*-
"""P3: 近/次近月期限价差 carry 因子（AMP 2013 价值维度的期货可交易版）。

构造逻辑：
  中金所国债期货每天恰好挂牌 3 个季月合约（数据检查确认：2808 日 × 3）。
  成本持有模型 F ≈ S·exp((r−y)·T)（r=资金利率，y=券息收益率）：
    y > r（正 carry，持券赚钱）→ (r−y)<0 → **远月相对近月贴水**；
    多头滚仓"卖贵的近月、买便宜的远月"，贴水即多头的正 roll yield。
  经验印证：2015 年债牛（carry 为正）价差>0 占比仅 3.7%，远月确实长期贴水。
  定义 roll_yield = (P_近月/P_次近月 - 1) × (365 / 到期间隔天数)，
  因子值 > 0 = 正持有收益环境（利多），符号之外不预设任何参数；
  叠加的套保压力/流动性成分（MOP §6 的 roll-yield 分解）同样被该价差捕捉。

无未来数据：t 日因子只用 t 日收盘价与合约代码（静态信息）；
信号经回测引擎的 t+1 开盘执行规则自然滞后一天。
摘牌月近月出现零成交僵尸价时，用次近月/远月（第三近）递补，
并要求递补合约持仓量 ≥ CARRY_MIN_OI 过滤死价。
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

_CODE_RE = re.compile(r"^[A-Z]{1,2}(\d{2})(\d{2})\.CFE$")


def contract_expiry(code: str) -> pd.Timestamp:
    """T2403.CFE → 2024-03-15（交割月第二个星期五 ≈ 月中，近似值，注释备案）。"""
    m = _CODE_RE.match(code)
    if not m:
        raise ValueError(f"无法解析合约代码: {code!r}")
    return pd.Timestamp(2000 + int(m.group(1)), int(m.group(2)), 15)


def build_carry_factor(
    union: pd.DataFrame, min_oi: float = 100.0
) -> pd.DataFrame:
    """从 (date, code) 并集长表构造期限价差因子。

    返回按日期索引的 DataFrame：
      near_code / next_code  当日使用的近月与次近月合约
      p_near / p_next        两合约收盘价
      spread_pct             原始价差 (P_next/P_near - 1)×100，>0 = 远月升水
      days_apart             两合约到期日间隔天数（自然日）
      roll_yield_ann         年化滚动收益（小数），>0 = 正持有收益（多头滚仓赚价差）
    """
    close_w = union.reset_index().pivot_table(index="date", columns="code", values="close")
    oi_w = union.reset_index().pivot_table(index="date", columns="code", values="oi")

    codes = sorted(close_w.columns, key=contract_expiry)
    close_s, oi_s = close_w[codes], oi_w[codes]

    # 逐行选近月/次近月：跳过无价或无持仓的死合约，取前两个"活"合约
    rows: list[dict] = []
    for d in close_s.index:
        picked: list[str] = []
        for c in codes:
            p = close_s.at[d, c]
            o = oi_s.at[d, c]
            if pd.notna(p) and p > 0 and pd.notna(o) and o >= min_oi:
                picked.append(c)
                if len(picked) == 2:
                    break
        if len(picked) < 2:
            continue
        near, nxt = picked
        p_n, p_x = float(close_s.at[d, near]), float(close_s.at[d, nxt])
        days = (contract_expiry(nxt) - contract_expiry(near)).days
        if days <= 0:
            continue
        spread = p_x / p_n - 1.0
        roll = p_n / p_x - 1.0  # 近月/次近月：>0 = 远月贴水 = 多头正 roll yield
        rows.append(
            {
                "date": d,
                "near_code": near,
                "next_code": nxt,
                "p_near": p_n,
                "p_next": p_x,
                "spread_pct": spread * 100.0,
                "days_apart": days,
                "roll_yield_ann": roll * 365.0 / days,
            }
        )
    if not rows:
        return pd.DataFrame(columns=["near_code", "next_code", "p_near", "p_next",
                                     "spread_pct", "days_apart", "roll_yield_ann"])
    out = pd.DataFrame(rows).set_index("date").sort_index()
    return out


def carry_signal(roll_yield: pd.Series) -> pd.Series:
    """carry 信号：roll_yield > 0 做多、< 0 做空（无参数符号规则）。

    经济含义：远月贴水（正 roll yield）= 持券收益高于资金成本 + 套保压力
    抬升的多头补偿，利多；远月升水则反之。方向的对错由回测与 IC 检验。
    """
    s = pd.Series(np.nan, index=roll_yield.index)
    s[roll_yield > 0] = 1.0
    s[roll_yield < 0] = -1.0
    return s
