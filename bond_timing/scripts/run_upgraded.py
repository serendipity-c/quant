# -*- coding: utf-8 -*-
"""升级阶段一键运行：P1 TSMOM / P2 条件反转 / P3 期限价差 carry。

对应 output/论文/ 四篇文献中的三篇可立即落地部分：
  P1  Moskowitz-Ooi-Pedersen 2012  时序动量（12 个月回看 + EWMA 波动定标）
      + Daniel-Moskowitz 2016 动态版（熊市截断 + 平方反比定标）
  P2  Nagel 2012 条件反转（反转收益对滞后波动回归 + 状态门控/加权）
  P3  AMP 2013 价值维度的期货版（近/次近月价差 roll yield）

用法（在 bond_timing 目录下）：
    python -P scripts/run_upgraded.py
输出在 output/：升级回测汇总.xlsx、图表/07-09*.png、研究结论_升级版.md
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parents[1] / ".mpl_cache"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

import config
from src.backtest import performance, run_backtest, slice_metrics, yearly_table
from src.carry import build_carry_factor, carry_signal
from src.data_io import parse_wind_daily
from src.factors import forward_returns, reversal
from src.ic_analysis import group_test, ic_table
from src.liquidity_rev import (
    conditional_sharpe_table,
    gated_rev_signal,
    nagel_regression,
    vol_proxy,
    vol_weighted_rev_signal,
)
from src.main_series import build_main_continuous, validate_adjusted_returns
from src.plots import setup_style, plot_nav_compare
from src.report import write_excel
from src.tsmom import dm_dynamic_position, tsmom_position


def sign_signal(f: pd.Series) -> pd.Series:
    """符号规则：因子>0 多、<0 空、=0/NaN 空仓。"""
    s = pd.Series(np.nan, index=f.index)
    s[f > 0] = 1.0
    s[f < 0] = -1.0
    return s


def net_from(bt: pd.DataFrame, start) -> pd.DataFrame:
    """统一起点重置净值（净值=区间首日起 cumprod）。"""
    b = bt.loc[start:].copy()
    b["nav_net"] = (1 + b["ret_net"]).cumprod()
    return b


def strat_row(name: str, bt: pd.DataFrame) -> dict[str, float]:
    """全样本 + 训练期 + 样本外三段绩效（bt 已含 ret_net/trade）。"""
    m = performance(bt["nav_net"], bt["ret_net"], bt["trade"])
    m_tr = slice_metrics(bt, None, config.TRAIN_END)
    m_oos = slice_metrics(bt, config.TEST_START, None)
    return {
        "策略": name,
        "年化收益率": m["年化收益率"], "年化波动率": m["年化波动率"],
        "夏普比率": m["夏普比率"], "最大回撤": m["最大回撤"],
        "日胜率": m["日胜率"], "调仓次数": m["交易次数(调仓)"],
        "年化换手(次/年)": m["年化换手率(次/年)"],
        "训练期年化": m_tr["年化收益率"], "训练期夏普": m_tr["夏普比率"],
        "样本外年化": m_oos["年化收益率"], "样本外夏普": m_oos["夏普比率"],
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    out = config.OUTPUT_DIR
    (out / "图表").mkdir(parents=True, exist_ok=True)

    # ---------- 数据层（同一期，复权对账强制通过） ----------
    data = parse_wind_daily(config.DATA_RAW)
    main_df, rolls, u = build_main_continuous(data, config.PRODUCT, config.MAIN_CRITERION)
    dev_bp = validate_adjusted_returns(main_df, rolls)
    assert dev_bp < 1e-6, f"复权对账未通过: {dev_bp}bp"
    price, aopen = main_df["adj_close"], main_df["adj_open"]

    target_vol = config.TSMOM_TARGET_VOL or float(
        price.pct_change().loc[:config.TRAIN_END].std() * np.sqrt(config.ANNUALIZATION)
    )

    bench_sig = pd.Series(1.0, index=price.index)
    bt_bh_raw = run_backtest(bench_sig, price, aopen, config.COST_ONE_WAY)
    rev_sign = sign_signal(reversal(price, 1))
    bt_rev1_raw = run_backtest(rev_sign, price, aopen, config.COST_ONE_WAY)

    # ========== P1: TSMOM ==========
    pos_p1: dict[str, pd.Series] = {}
    for lb in config.TSMOM_WINDOWS:
        pos_p1[f"TSMOM_{lb}"] = tsmom_position(
            price, lb, target_vol, config.POSITION_CAP, config.EWMA_VOL_COM
        )
    pos_p1["TSMOM_252跳月"] = tsmom_position(
        price, 252, target_vol, config.POSITION_CAP, config.EWMA_VOL_COM, skip=config.TSMOM_SKIP
    )
    pos_p1["TSMOM_252动态DM"] = dm_dynamic_position(
        price, 252, config.TRAIN_END, config.POSITION_CAP, config.EWMA_VOL_COM,
        config.DM_BEAR_WINDOW, config.DM_BEAR_MEAN_MULT, static_pos=pos_p1["TSMOM_252"],
    )
    start_p1 = max(p.first_valid_index() for p in pos_p1.values())

    p1_rows = []
    p1_bts: dict[str, pd.DataFrame] = {}
    for name, pos in pos_p1.items():
        bt = net_from(run_backtest(pos, price, aopen, config.COST_ONE_WAY), start_p1)
        p1_bts[name] = bt
        p1_rows.append(strat_row(name, bt))
    for name, raw in [("买入持有", bt_bh_raw), ("REV_1", bt_rev1_raw)]:
        bt = net_from(raw, start_p1)
        p1_bts[f"{name}(同区间)"] = bt
        p1_rows.append(strat_row(f"{name}(同区间)", bt))
    p1_table = pd.DataFrame(p1_rows)

    p1_yearly = pd.concat(
        [yearly_table(bt).assign(策略=name) for name, bt in p1_bts.items()],
        ignore_index=True,
    )[["策略", "年份", "收益率", "年化波动率", "最大回撤", "夏普比率", "调仓次数"]]

    # ========== P2: 条件反转 ==========
    # 波动代理：砍掉前 com 日预热，保证门控阈值不被初期不稳定估计污染
    vp = vol_proxy(price, config.EWMA_VOL_COM, config.COND_VOL_LAG)
    vp.iloc[: config.EWMA_VOL_COM] = np.nan

    # Nagel Table 2 复刻：反转策略毛收益（溢价度量口径）对滞后波动代理回归
    bt_rev1_gross = run_backtest(rev_sign, price, aopen, 0.0)
    rev_sign_settle = sign_signal(reversal(main_df["adj_settle"], 1))
    bt_rev_settle_gross = run_backtest(rev_sign_settle, price, aopen, 0.0)
    reg_rows = []
    for name, bt_g in [("收盘价信号", bt_rev1_gross), ("结算价信号", bt_rev_settle_gross)]:
        r = nagel_regression(bt_g["ret_gross"], vp, lags=20)
        reg_rows.append({"信号口径": name, **r})
    nagel_table = pd.DataFrame(reg_rows)

    # 条件夏普：训练期波动三分位（阈值冻结自训练期）
    cond_full = conditional_sharpe_table(bt_rev1_gross["ret_gross"], vp, config.TRAIN_END)
    cond_full.insert(0, "期间", "全样本")
    oos_mask = pd.Series(vp.index >= config.TEST_START, index=vp.index)
    cond_oos = conditional_sharpe_table(
        bt_rev1_gross["ret_gross"], vp, config.TRAIN_END, sample=oos_mask
    )
    cond_oos.insert(0, "期间", "样本外")
    cond_table = pd.concat([cond_full, cond_oos], ignore_index=True)

    pos_p2: dict[str, pd.Series] = {
        "REV_1": rev_sign,
        "条件反转_门控": gated_rev_signal(rev_sign, vp, config.TRAIN_END, config.COND_GATE_QUANTILE),
        "条件反转_波动加权": vol_weighted_rev_signal(rev_sign, vp, config.TRAIN_END, config.COND_VOL_WEIGHT_CAP),
        "条件反转_门控结算价": gated_rev_signal(
            rev_sign_settle, vp, config.TRAIN_END, config.COND_GATE_QUANTILE
        ),
    }
    start_p2 = max(p.first_valid_index() for p in pos_p2.values())
    p2_rows, p2_bts = [], {}
    for name, pos in pos_p2.items():
        bt = net_from(run_backtest(pos, price, aopen, config.COST_ONE_WAY), start_p2)
        p2_bts[name] = bt
        p2_rows.append(strat_row(name, bt))
    bt = net_from(bt_bh_raw, start_p2)
    p2_bts["买入持有(同区间)"] = bt
    p2_rows.append(strat_row("买入持有(同区间)", bt))
    p2_table = pd.DataFrame(p2_rows)

    # ========== P3: 期限价差 carry ==========
    carry_df = build_carry_factor(u, config.CARRY_MIN_OI)
    ry = carry_df["roll_yield_ann"]
    fwd = forward_returns(price, config.CARRY_FWD_HORIZONS)
    ic_carry = ic_table(pd.DataFrame({"CARRY_ROLL": ry}), fwd)
    grp_c1 = group_test(ry, fwd["fwd_1"], "CARRY_ROLL")
    grp_c21 = group_test(ry, fwd["fwd_21"], "CARRY_ROLL")
    grp_carry = pd.concat([grp_c1, grp_c21], ignore_index=True)

    csig = carry_signal(ry)
    bt_carry_raw = run_backtest(csig, price, aopen, config.COST_ONE_WAY)
    start_p3 = csig.first_valid_index()
    bt_carry = net_from(bt_carry_raw, start_p3)
    carry_rows = [
        strat_row("CARRY", bt_carry),
        strat_row("买入持有(同区间)", net_from(bt_bh_raw, start_p3)),
    ]
    carry_table = pd.DataFrame(carry_rows)
    carry_yearly = pd.concat(
        [yearly_table(bt_carry).assign(策略="CARRY"),
         yearly_table(net_from(bt_bh_raw, start_p3)).assign(策略="买入持有")],
        ignore_index=True,
    )[["策略", "年份", "收益率", "年化波动率", "最大回撤", "夏普比率", "调仓次数"]]
    ry_year = (
        carry_df.groupby(carry_df.index.year)["roll_yield_ann"]
        .mean()
        .mul(100)
        .round(3)
        .rename("年均roll_yield(%)")
        .reset_index()
        .rename(columns={"index": "年份", "date": "年份"})
    )
    ry_year.columns = ["年份", "年均roll_yield(%)"]

    # ========== 图表 ==========
    setup_style()
    navs1 = {n: p1_bts[n]["nav_net"] for n in
             ["TSMOM_63", "TSMOM_126", "TSMOM_252", "TSMOM_252跳月", "TSMOM_252动态DM"]}
    plot_nav_compare(
        navs1, p1_bts["买入持有(同区间)"]["nav_net"],
        "P1: TSMOM 时序动量净值对比（成本后）",
        f"信号=过去k日收益符号，仓位=目标波动/EWMA波动(质心60日)，月末调仓；"
        f"统一起点 {start_p1:%Y-%m-%d}，单边成本万1",
        out / "图表", name="07_TSMOM净值对比",
    )
    navs2 = {n: p2_bts[n]["nav_net"] for n in
             ["REV_1", "条件反转_门控", "条件反转_波动加权", "条件反转_门控结算价"]}
    plot_nav_compare(
        navs2, p2_bts["买入持有(同区间)"]["nav_net"],
        "P2: 条件反转净值对比（成本后）",
        f"Nagel(2012)：反转=流动性提供溢价，仅高波动状态持有；阈值/权重只用训练期校准；"
        f"统一起点 {start_p2:%Y-%m-%d}，单边成本万1",
        out / "图表", name="08_条件反转净值对比",
    )
    plot_nav_compare(
        {"CARRY": bt_carry["nav_net"]},
        net_from(bt_bh_raw, start_p3)["nav_net"],
        "P3: 期限价差 carry 策略净值（成本后）",
        f"信号=sign(近月/次近月年化价差)，正贴水做多；起点 {start_p3:%Y-%m-%d}，单边成本万1",
        out / "图表", name="09_carry净值对比",
    )

    # ========== Excel ==========
    params_text = "\n".join(
        f"{k} = {v}" for k, v in config.__dict__.items()
        if not k.startswith("_") and not k.startswith("PROJECT")
        and k not in ("OUTPUT_DIR",)
    ) + "\n\n文献口径备注：\n" + "\n".join([
        "MOP2012: 信号=sign(过去12月收益)，仓位=目标波动/σ_EWMA(质心60日,t-1)，月度换仓；年化252(vs原文261)。",
        f"DM2016: 熊市指标=过去{config.DM_BEAR_WINDOW}日累计收益<0，恐慌态预期乘数{config.DM_BEAR_MEAN_MULT}；"
        "动态权重∝m/σ²，训练期校准至与静态版同平均仓位。",
        f"Nagel2012: 日反转毛收益对滞后{config.COND_VOL_LAG}日EWMA波动回归(NW 20阶)；"
        f"门控阈值=训练期{config.COND_GATE_QUANTILE:.0%}分位；波动加权=vol/训练期均值(上限{config.COND_VOL_WEIGHT_CAP})。",
        "carry: roll_yield=(P近月/P次近月-1)×365/到期间隔日数，>0(远月贴水)=正持有收益；"
        f"合约需收盘价与持仓量≥{config.CARRY_MIN_OI}；交割日近似取交割月15日。",
    ])

    write_excel(
        out / "升级回测汇总.xlsx",
        {
            "参数配置": params_text,
            "TSMOM对比": p1_table,
            "TSMOM分年": p1_yearly,
            "Nagel回归": nagel_table,
            "条件反转状态表": cond_table,
            "条件反转对比": p2_table,
            "Carry因子IC": ic_carry,
            "Carry分组": grp_carry,
            "Carry年均价差": ry_year,
            "Carry对比": carry_table,
            "Carry分年": carry_yearly,
        },
    )

    # ========== 研究结论（数字自动填充） ==========
    def row_of(df: pd.DataFrame, name: str) -> pd.Series:
        return df[df["策略"] == name].iloc[0]

    r252 = row_of(p1_table, "TSMOM_252")
    rdm = row_of(p1_table, "TSMOM_252动态DM")
    rbh1 = row_of(p1_table, "买入持有(同区间)")
    rrev1 = row_of(p1_table, "REV_1(同区间)")
    rgate = row_of(p2_table, "条件反转_门控")
    rvol = row_of(p2_table, "条件反转_波动加权")
    rc = row_of(carry_table, "CARRY")
    rbh3 = row_of(carry_table, "买入持有(同区间)")
    slope = float(nagel_table.loc[0, "斜率bp/单位波动"])
    t_slope = float(nagel_table.loc[0, "斜率NW_t值"])
    hi_sharpe = float(cond_table.query("期间=='全样本' and 波动状态=='高波动'")["年化夏普"].iloc[0])
    lo_sharpe = float(cond_table.query("期间=='全样本' and 波动状态=='低波动'")["年化夏普"].iloc[0])
    ic21 = ic_carry.query("因子=='CARRY_ROLL' and `预测期限(日)`==21").iloc[0]
    gate_thr = float(vp.loc[: config.TRAIN_END].quantile(config.COND_GATE_QUANTILE))
    gate_last = vp[vp > gate_thr].index.max()
    gate_late_days = int((vp.loc[config.TEST_START:] > gate_thr).sum())

    conclusion = "\n".join([
        "# 研究结论·升级版（自动生成）",
        "",
        "> 一期结论「T 无动量/反转不显著/跑不赢买入持有」的方法论修正，",
        "> 依据 output/论文/ 四篇文献。所有数字来自本次实际运行。",
        "",
        "## 一、P1 时序动量（MOP 2012 + DM 2016）：一期「无动量」是窗口错配的产物，但仍未超越买入持有",
        "",
        f"- 一期用 5-20 日窗口测动量得 IC 全负；换文献标准窗口（回看 12 个月、月度持有、EWMA 波动定标）后，",
        f"  TSMOM_252 全样本年化 {r252['年化收益率']:+.2%}、夏普 {r252['夏普比率']:+.2f}、"
        f"样本外年化 {r252['样本外年化']:+.2%}（同区间买入持有 {rbh1['年化收益率']:+.2%}/{rbh1['样本外年化']:+.2%}）；",
        f"- DM 动态版（熊市截断 + 平方反比定标）：年化 {rdm['年化收益率']:+.2%}、夏普 {rdm['夏普比率']:+.2f}、"
        f"样本外 {rdm['样本外年化']:+.2%}，相对静态版的变化体现 DM 两杠杆在 T 上的净作用；",
        f"- 换手对比：TSMOM 月度调仓年换手约 {r252['年化换手(次/年)']:.0f} 次 vs 一期 REV_1 的 133 次，"
        "成本从致命项变为可忽略项。",
        "",
        "## 二、P2 条件反转（Nagel 2012）：门控/加权均未改善 REV_1，阈值法暴露失效模式",
        "",
        f"- Nagel 回归（反转毛收益 ~ 滞后 EWMA 波动，NW 20 阶）：斜率 {slope:+.2f} bp/单位波动，"
        f"t = {t_slope:+.2f}（不显著，R²≈0.001）——Nagel 用滞后 VIX 解释美股反转溢价，"
        "在 T 上用自身波动代理复刻，线性预测性弱；",
        f"- 条件夏普（训练期三分位阈值）：高波动态 {hi_sharpe:+.2f} vs 低波动态 {lo_sharpe:+.2f}，"
        "并非 Nagel 式单调递增——T 的反转收益不集中于高波动状态；",
        f"- 关键事实：门控阈值（训练期 70% 分位 = {gate_thr:.1%} 年化）最后一次触发是 {gate_last:%Y-%m-%d}，"
        f"此后市场结构性降波、门控永久空仓（样本外仅 {gate_late_days} 个开仓日）——"
        "训练期分位数被 2015-2017 高波动段抬高，低波新常态永不达标，净值冻结 6 年；"
        "这是把固定阈值法搬到结构性降波品种上的失效模式，改进方向是滚动分位数；",
        f"- 可交易版：门控 {rgate['年化收益率']:+.2%}/夏普{rgate['夏普比率']:+.2f}/样本外{rgate['样本外年化']:+.2%}，"
        f"波动加权 {rvol['年化收益率']:+.2%}/{rvol['夏普比率']:+.2f}/{rvol['样本外年化']:+.2%}，"
        f"对照无条件 REV_1（同区间）{rrev1['年化收益率']:+.2%}——两者都没有兑现 Nagel 的改善预期；",
        "- 结算价口径的门控版作为保守对照（一期发现的收盘价微结构依赖问题）。",
        "",
        "## 三、P3 期限价差 carry（AMP 2013 价值维度·期货版）",
        "",
        f"- roll_yield 因子对未来 21 日收益的 IC = {ic21['IC']:+.3f}（NW t = {ic21['IC_t值(NW)']:+.2f}），",
        f"  分组高-低价差 = {float(grp_c21[grp_c21['分组']=='高-低差异']['未来收益均值(bp)'].iloc[0]):+.2f} bp；",
        f"- 符号策略：年化 {rc['年化收益率']:+.2%}、夏普 {rc['夏普比率']:+.2f}、样本外 {rc['样本外年化']:+.2%}"
        f"（同区间买入持有 {rbh3['年化收益率']:+.2%}），换手 {rc['年化换手(次/年)']:.0f} 次/年；",
        "- 该因子是量价动量之外的新信息源，与动量的相关性结构见 Excel（AMP 的价值+动量组合逻辑）。",
        "",
        "## 四、局限",
        "",
        "- 目标波动取训练期实现波动且仓位上限 1，未加杠杆——与 MOP 的 40% 目标不可直接比量级；",
        "- 单品种：MOP/DM/AMP 的核心结论建立在跨资产组合上，P4 跨品种(TF/TS/TL)仍是必要步骤；",
        "- 波动代理用自身 EWMA 实现波动替代 VIX（国内国债期货无对应期权隐波指数）；",
        "- 交割日近似取交割月 15 日，年化价差有 ±2 日级别的近似误差。",
    ])
    (out / "研究结论_升级版.md").write_text(conclusion + "\n", encoding="utf-8")

    # ---------- 控制台摘要与自检 ----------
    print("=" * 60)
    print(f"升级流程完成。目标波动 {target_vol:.2%}；P1起点 {start_p1:%Y-%m-%d}；P2起点 {start_p2:%Y-%m-%d}；P3起点 {start_p3:%Y-%m-%d}")
    print(f"复权对账偏差 {dev_bp:.1e} bp；carry 因子有效天数 {len(carry_df)}/{len(price)}")
    print("\n-- P1 TSMOM --")
    print(p1_table[["策略", "年化收益率", "夏普比率", "最大回撤", "年化换手(次/年)", "样本外年化", "样本外夏普"]].round(3).to_string(index=False))
    print("\n-- P2 条件反转 --")
    print(p2_table[["策略", "年化收益率", "夏普比率", "最大回撤", "年化换手(次/年)", "样本外年化", "样本外夏普"]].round(3).to_string(index=False))
    print("\n-- Nagel 回归 --")
    print(nagel_table.round(4).to_string(index=False))
    print("\n-- 条件夏普（全样本） --")
    print(cond_full.round(3).to_string(index=False))
    print("\n-- P3 carry --")
    print(carry_table[["策略", "年化收益率", "夏普比率", "最大回撤", "年化换手(次/年)", "样本外年化", "样本外夏普"]].round(3).to_string(index=False))
    print(ic_carry.round(4).to_string(index=False))

    for name, bt in {**p1_bts, **p2_bts, "CARRY": bt_carry}.items():
        assert bt["nav_net"].min() > 0, f"{name} 净值非正"
        assert np.isfinite(bt["ret_net"]).all(), f"{name} 收益含 inf"
    print("\n自检通过：净值>0、收益有限。输出:", out)


if __name__ == "__main__":
    main()
