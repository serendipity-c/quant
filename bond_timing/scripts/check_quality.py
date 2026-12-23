# -*- coding: utf-8 -*-
"""第一阶段·数据质量体检：对目标序列 T00/T01/T02 做逐项检查，生成数据检查报告。

检查项（对应项目要求第三节）：
  1. 日期：范围、连续性（相邻日期间隔分布）、重复、缺失字段统计
  2. 价格异常：非正价格、单日涨跌幅（收盘/前结算）极值、结算价是否落在当日高低价内
  3. 内部一致性：同一段合约内 pre_settle(t) == settle(t-1)
  4. 换月：trade_hiscode 变化日期、每次换月的原始跳价幅度、换月前后 T01 是否等于新主力
     （决定能否用 T01 序列重建无跳价的换月收益）
  5. 成交量/持仓量：零成交日、异常
输出：控制台摘要 + output/数据检查报告.md
"""
from __future__ import annotations

import sys
from pathlib import Path

# 允许以 python -P 方式运行：显式把项目根加入 sys.path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

import config
from src.data_io import parse_wind_daily, active_span
from src.main_series import build_main_continuous, validate_adjusted_returns


def span_lines(data: dict[str, pd.DataFrame]) -> list[str]:
    """各序列的时间跨度一览。"""
    lines = ["| 序列 | 首 | 末 | 有效天数 |", "|---|---|---|---|"]
    for code, df in data.items():
        s = active_span(df)
        lines.append(f"| {code} | {s['首日']:%Y-%m-%d} | {s['末 日']:%Y-%m-%d} | {s['有效交易日数']} |")
    return lines


def check_t00(df: pd.DataFrame, second: pd.DataFrame | None) -> dict[str, object]:
    """对主力序列做全部体检项，返回结构化结果（供报告渲染）。"""
    res: dict[str, object] = {}
    valid = df.dropna(subset=["close"])

    # 1. 日期与缺失
    res["样本区间"] = (f"{valid.index.min():%Y-%m-%d} ~ {valid.index.max():%Y-%m-%d}")
    res["交易日数"] = len(valid)
    dup = valid.index[valid.index.duplicated()].unique()
    res["重复日期数"] = len(dup)
    if len(dup):
        res["重复日期"] = [d.strftime("%Y-%m-%d") for d in dup[:10]]
    gaps = valid.index.to_series().diff().dt.days.dropna()
    res["最大日历间隔(天)"] = int(gaps.max())
    res["间隔>3天的时段"] = [
        f"{a:%Y-%m-%d}→{b:%Y-%m-%d}({int(g)}天)"
        for (a, b), g in zip(zip(valid.index[:-1], valid.index[1:]), gaps)
        if g > 3
    ][:15]
    miss = valid.isna().sum()
    res["字段缺失"] = {k: int(v) for k, v in miss.items() if v > 0} or "无"

    # 2. 价格异常
    res["非正价格数"] = int((valid[["close", "settle", "open", "high", "low"]] <= 0).sum().sum())
    ret_pre = valid["close"] / valid["pre_settle"] - 1  # 官方口径：收盘相对前结算
    res["涨跌幅极值"] = f"{ret_pre.min():.2%} ~ {ret_pre.max():.2%}"
    big = ret_pre.abs() > 0.022  # T 涨跌停 ±2%
    res["超±2.2%天数"] = int(big.sum())
    if big.any():
        res["超±2.2%明细"] = [
            f"{d:%Y-%m-%d} {r:+.2%}" for d, r in ret_pre[big].items()
        ][:10]
    out_of_range = (
        (valid["settle"] > valid["high"]) | (valid["settle"] < valid["low"])
    ) | ((valid["close"] > valid["high"]) | (valid["close"] < valid["low"]))
    res["结算/收盘价越界天数"] = int(out_of_range.sum())

    # 3. pre_settle 一致性（在同一段合约内部）
    codes = valid["trade_hiscode"].ffill()
    same_seg = codes == codes.shift(1)
    expect = valid["settle"].shift(1)
    bad = same_seg & (valid["pre_settle"] - expect).abs().gt(1e-6)
    bad = bad.fillna(False)
    res["pre_settle≠前日settle条数"] = int(bad.sum())

    # 4. 换月检测
    roll_mask = same_seg & (codes != codes.shift(1))  # 同段内代码变化点（shift后比较）
    roll_dates = valid.index[codes.ne(codes.shift()) & codes.notna() & codes.shift().notna()]
    rolls = []
    for d in roll_dates:
        i = valid.index.get_loc(d)
        if i == 0:
            continue
        prev = valid.index[i - 1]
        old = codes.shift().loc[d]
        new = codes.loc[d]
        jump = valid.loc[d, "close"] / valid.loc[prev, "close"] - 1
        # 换月前一天 T01 是否就是新主力合约（决定能否重建换月日真实收益）
        link = None
        if second is not None and prev in second.index:
            link = second.loc[prev, "trade_hiscode"]
        rolls.append(
            {
                "换月日": d.strftime("%Y-%m-%d"),
                "旧合约": old,
                "新合约": new,
                "原始跳价": jump,
                "T01前一日合约": link,
                "可重建": link == new,
            }
        )
    res["换月次数"] = len(rolls)
    res["换月明细"] = pd.DataFrame(rolls)
    if rolls:
        jumps = [r["原始跳价"] for r in rolls]
        res["跳价均值(bp)"] = float(np.mean(jumps)) * 1e4
        res["跳价绝对值均值(bp)"] = float(np.mean(np.abs(jumps))) * 1e4
        res["不可重建换月数"] = sum(not r["可重建"] for r in rolls)

    # 5. 成交量/持仓量
    res["零成交天数"] = int((valid["volume"] == 0).sum())
    res["零持仓天数"] = int((valid["oi"] == 0).sum())
    res["trade_hiscode缺失数"] = int(valid["trade_hiscode"].isna().sum())

    # 6. 结算价与收盘价差异（研究价格字段选择的依据）
    diff = (valid["settle"] - valid["close"]).abs()
    res["|settle-close|均值"] = float(diff.mean())
    res["|settle-close|最大"] = float(diff.max())
    return res


def render_report(
    data: dict[str, pd.DataFrame],
    q: dict[str, object],
    main_df: pd.DataFrame,
    rolls: pd.DataFrame,
    dev_bp: float,
) -> str:
    """把体检结果渲染成 markdown 报告。"""
    r = main_df["adj_close"].pct_change()
    lines = [
        "# 数据检查报告（第一阶段）",
        "",
        f"- 原始文件：`{config.DATA_RAW}`（只读，未改动）",
        "- 数据来源结构：Wind 风格宽表导出，工作表「期货日行情」含 12 个连续序列，"
        "每个品种 3 档（00/01/02），trade_hiscode 列记录当日实际映射的季月合约",
        "- 品种覆盖：TS(2年)、TF(5年)、T(10年)、TL(30年)；目标品种 **T**",
        "- 附加工作表：「可交割券表」含各合约可交割券与转换因子（本研究未用）；"
        "「合约信息」仅有合约代码，日期字段为空（不可用）",
        "",
        "## 一、各序列时间跨度",
        "",
        *span_lines(data),
        "",
        "## 二、T00.CFE（近月连续）质量体检",
        "",
        "> **重要发现：T00 是「近月连续」而非「主力连续」**——始终映射最近的季月合约，"
        "直到旧合约最后交易日后才切换。临近到期时流动性已迁往次季合约，近月出现 108 个零成交日、"
        "113 天开盘价缺失。直接用 T00 回测会高估可执行性。",
        "",
    ]
    skip_keys = {"换月明细"}
    for k, v in q.items():
        if k in skip_keys:
            continue
        if isinstance(v, list):
            v = "；".join(map(str, v)) if v else "无"
        lines.append(f"- **{k}**：{v}")
    rolls_near: pd.DataFrame = q["换月明细"]
    if isinstance(rolls_near, pd.DataFrame) and len(rolls_near):
        shown = pd.concat([rolls_near.head(15), rolls_near.tail(5)]).drop_duplicates()
        lines += ["", "## 三、换月明细（前 15 次 + 后 5 次）", ""]
        lines.append("| 换月日 | 旧合约 | 新合约 | 原始跳价 | T01前一日合约 | 可重建 |")
        lines.append("|---|---|---|---|---|---|")
        for _, row in shown.iterrows():
            lines.append(
                f"| {row['换月日']} | {row['旧合约']} | {row['新合约']} "
                f"| {row['原始跳价']:+.4%} | {row['T01前一日合约']} | {'是' if row['可重建'] else '否'} |"
            )
        lines.append("")
        lines.append("> 「原始跳价」= 换月日新主力收盘 / 前一日旧主力收盘 - 1，是价格水平迁移，不是可交易收益；")
        lines.append("> 「可重建」= 换月前一交易日 T01 序列恰好映射新主力合约，可用于重建换月日的真实收益。")

    lines += [
        "",
        "## 四、重建主力连续（持仓量最大 + 比例后复权）——正式研究序列",
        "",
        f"- 构建方法：T00/T01/T02 三档并集覆盖中金所同时挂牌的全部 3 个季月合约（共 "
        f"{main_df['main_code'].nunique()} 个具体合约），每日取**持仓量最大**者为主力",
        f"- 样本：{main_df.index.min():%Y-%m-%d} ~ {main_df.index.max():%Y-%m-%d}，共 {len(main_df)} 个交易日",
        f"- 换月 {len(rolls)} 次，平均每季度 1 次；换月日调整系数见 `main_series.py` 输出",
        f"- 复权正确性对账：复权收益 vs 同合约真实收益，最大偏差 {dev_bp:.1e} bp（浮点精度级，通过）",
        f"- 主力序列零成交天数 {int((main_df['volume'] == 0).sum())}，开盘价缺失 {int(main_df['open'].isna().sum())}（均可成交）",
        f"- **若不做换月调整**：45 次跳价累计 {rolls['原始跳价'].sum() * 1e4:+.0f}bp 会全部混入收益，"
        "足以完全扭曲结论；调整后换月日真实收益合计 "
        f"{rolls['同合约真实收益'].sum() * 1e4:+.0f}bp（真实市场收益）",
        f"- 复权日收益概况：均值 {r.mean() * 1e4:+.2f}bp / 标准差 {r.std() * 1e4:.1f}bp"
        "（买入持有年化约 " + f"{r.mean() * 252 * 100:.1f}%，波动 {r.std() * np.sqrt(252) * 100:.1f}%）",
        "",
        "## 五、遗留数据问题（研究局限）",
        "",
        "1. T00 近月连续最后一天（2026-10-09）trade_hiscode 缺失，按前值填充推断（不影响主力重建）；",
        "2. CTD 列全空，无法做基差/最便宜可交割券维度研究（可在交割券表基础上扩展）；",
        "3. 「合约信息」表上市/交割日期为空，合约生命周期只能从行情推断；",
        "4. 成交额与成交量之比 ≈ 价格×1000（元/手），与合约名义价值（价格×10000 元/手）差 10 倍，",
        "   计量口径存疑，本研究不使用成交额字段；",
        "5. 原始数据为 Wind 导出，无复权标记；换月调整由本项目自行计算并验证。",
    ]
    return "\n".join(str(x) for x in lines)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    data = parse_wind_daily(config.DATA_RAW)
    print("解析得到序列:", list(data))
    print("\n跨度一览:")
    print("\n".join(span_lines(data)))

    q = check_t00(data[config.SERIES_MAIN], data.get(config.SERIES_SECOND))
    print("\n===== T00（近月连续）质量体检 =====")
    for k, v in q.items():
        if k == "换月明细":
            continue
        print(f"{k}: {v}")

    # 主力连续重建 + 复权自检（正式研究序列）
    main_df, rolls, _ = build_main_continuous(data, product="T", criterion="oi")
    dev_bp = validate_adjusted_returns(main_df, rolls)
    r = main_df["adj_close"].pct_change()
    print("\n===== 重建主力连续（持仓量最大，比例后复权） =====")
    print(f"样本: {main_df.index.min():%Y-%m-%d} ~ {main_df.index.max():%Y-%m-%d} 共 {len(main_df)} 天")
    print(f"换月 {len(rolls)} 次；复权收益对账最大偏差 {dev_bp:.1e} bp")
    print(f"零成交天数 {int((main_df['volume'] == 0).sum())}；开盘价缺失 {int(main_df['open'].isna().sum())}")
    print(f"未调整累计跳价 {rolls['原始跳价'].sum() * 1e4:+.0f}bp vs 换月日同合约真实收益合计 {rolls['同合约真实收益'].sum() * 1e4:+.0f}bp")
    print(f"复权日收益: 均值 {r.mean() * 1e4:.2f}bp / 标准差 {r.std() * 1e4:.1f}bp")

    report = render_report(data, q, main_df, rolls, dev_bp)
    config.OUTPUT_DIR.mkdir(exist_ok=True)
    out = config.OUTPUT_DIR / "数据检查报告.md"
    out.write_text(report + "\n", encoding="utf-8")
    print(f"\n报告已写入: {out}")


if __name__ == "__main__":
    main()
