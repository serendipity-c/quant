# -*- coding: utf-8 -*-
"""一键运行全流程：数据 → 因子 → 单因子检验 → 多因子 → Excel/图表/结论。

用法（在 bond_timing 目录下）：
    python -P scripts/run_all.py
输出全部落在 output/：因子回测汇总.xlsx、图表/*.png、研究结论.md
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# matplotlib 缓存目录重定向到项目内，避免系统盘（C:）空间不足导致渲染失败
os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parents[1] / ".mpl_cache"))

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

import config
from src.backtest import performance, run_backtest, slice_metrics, yearly_table
from src.data_io import parse_wind_daily
from src.factors import build_all_factors, forward_returns, volatility
from src.ic_analysis import (
    group_test,
    ic_by_year,
    ic_one_factor,
    ic_table,
    vol_state_analysis,
)
from src.main_series import build_main_continuous, validate_adjusted_returns
from src.multi_factor import (
    annualized_vol,
    equal_weight_combo,
    rolling_zscore,
    three_state_signal,
    train_corr_matrix,
    vol_targeted_position,
)
from src.plots import (
    CAT_COLOR,
    setup_style,
    plot_drawdown,
    plot_group_returns,
    plot_ic,
    plot_nav_compare,
    plot_yearly_returns,
)
from src.report import conclusion_markdown, metrics_frame, write_excel

DIRECTION_FACTORS = ["MOM_5", "MOM_10", "MOM_20", "REV_1", "REV_3", "REV_5"]


def sign_signal(f: pd.Series) -> pd.Series:
    """单因子符号规则：因子>0 多、<0 空、=0 空仓（无参数基线）。"""
    s = pd.Series(np.nan, index=f.index)
    s[f > 0] = 1.0
    s[f < 0] = -1.0
    return s


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    out = config.OUTPUT_DIR
    (out / "图表").mkdir(parents=True, exist_ok=True)

    # ---------- 数据层 ----------
    data = parse_wind_daily(config.DATA_RAW)
    main_df, rolls, _ = build_main_continuous(data, config.PRODUCT, config.MAIN_CRITERION)
    dev_bp = validate_adjusted_returns(main_df, rolls)
    assert dev_bp < 1e-6, f"复权对账未通过: {dev_bp}bp"
    price, aopen = main_df["adj_close"], main_df["adj_open"]

    factors = build_all_factors(price)
    fwd = forward_returns(price, config.FORWARD_HORIZONS)

    # 统一单因子回测起点：6 个方向因子全部可用的首日
    start = factors[DIRECTION_FACTORS].dropna().index.min()

    # ---------- 单因子：IC / 分组 / 回测 ----------
    ic_all = ic_table(factors, fwd)
    ic1 = ic_all[ic_all["预测期限(日)"] == 1].set_index("因子")

    group_tables = [
        group_test(factors[c], fwd["fwd_1"], c) for c in DIRECTION_FACTORS
    ]
    group_all = pd.concat(group_tables, ignore_index=True)

    # 分年 IC（h=1）
    year_ic = pd.DataFrame(
        {c: ic_by_year(factors[c], fwd["fwd_1"]) for c in factors.columns}
    ).T
    year_ic.columns.name = "年份"

    # 稳健性：结算价口径的因子 IC（h=1）
    fac_settle = build_all_factors(main_df["adj_settle"])
    fwd_settle = forward_returns(main_df["adj_settle"], [1])
    ic_settle = ic_table(fac_settle, fwd_settle)
    ic_settle = ic_settle[ic_settle["预测期限(日)"] == 1].drop(columns=["预测期限(日)"])

    price_s = price.loc[start:]
    aopen_s = aopen.loc[start:]
    single_bt: dict[str, pd.DataFrame] = {}
    single_metrics: dict[str, dict] = {}
    bench_sig = pd.Series(1.0, index=price.index)
    for name in ["买入持有"] + DIRECTION_FACTORS:
        sig = bench_sig if name == "买入持有" else sign_signal(factors[name])
        bt = run_backtest(sig, price, aopen, config.COST_ONE_WAY)
        bt = bt.loc[start:]
        # 从统一起点重置净值
        bt["nav_gross"] = (1 + bt["ret_gross"]).cumprod()
        bt["nav_net"] = (1 + bt["ret_net"]).cumprod()
        single_bt[name] = bt
        m_net = performance(bt["nav_net"], bt["ret_net"], bt["trade"])
        m_gross = performance(bt["nav_gross"], bt["ret_gross"], bt["trade"])
        m_oos = slice_metrics(bt, config.TEST_START, None)
        single_metrics[name] = {
            "年化收益率_成本前": m_gross["年化收益率"],
            "年化收益率_成本后": m_net["年化收益率"],
            "年化波动率": m_net["年化波动率"],
            "夏普_成本前": m_gross["夏普比率"],
            "夏普_成本后": m_net["夏普比率"],
            "最大回撤": m_net["最大回撤"],
            "日胜率": m_net["日胜率"],
            "调仓次数": m_net["交易次数(调仓)"],
            "年化换手(次/年)": m_net["年化换手率(次/年)"],
            "样本外年化": m_oos["年化收益率"],
            "样本外夏普": m_oos["夏普比率"],
        }
    single_table = metrics_frame(single_metrics)
    best_single = (
        single_table[single_table["策略"] != "买入持有"]
        .sort_values("夏普_成本后", ascending=False)
        .iloc[0]["策略"]
    )

    # 成本敏感性（成本前 / 万0.5 / 万1 / 万2）
    sens_rows = []
    for name in [best_single, "MOM_20", "REV_1"]:
        sig = sign_signal(factors[name])
        for cost in [0.0, 0.00005, config.COST_ONE_WAY, 0.0002]:
            bt = run_backtest(sig, price, aopen, cost).loc[start:]
            m = performance((1 + bt["ret_net"]).cumprod(), bt["ret_net"], bt["trade"])
            sens_rows.append(
                {"策略": name, "单边成本": cost, "年化收益率": m["年化收益率"], "夏普比率": m["夏普比率"]}
            )
    cost_sens = pd.DataFrame(sens_rows)

    # ---------- 多因子 ----------
    # 组合池：方向因子（动量+反转）。波动率不进方向组合，仅用于风险管理。
    direction_pool = [c for c in factors.columns if c.startswith(("MOM", "REV"))]
    train_ic = pd.Series(
        {
            c: ic_one_factor(factors[c].loc[:config.TRAIN_END], fwd["fwd_1"].loc[:config.TRAIN_END], 1).get("IC", 0)
            for c in direction_pool
        }
    )
    train_ic_abs = train_ic.abs()
    keep, corr_train = train_corr_matrix(
        factors[direction_pool], config.TRAIN_END, config.CORR_DROP_THRESHOLD, train_ic_abs
    )

    z = factors[keep].apply(lambda s: rolling_zscore(s, config.ZSCORE_WINDOW, config.ZSCORE_MIN_PERIODS))
    combo_z = equal_weight_combo(z)
    combo_sig = three_state_signal(combo_z, config.SIGNAL_THRESHOLD)

    # 符号对齐版：z 分数乘以训练期 IC 的符号（仅用训练期信息），
    # 使每个因子按「训练期预测方向」投票；解决负 IC 因子等权拖累组合的结构问题
    z_aligned = z.mul(np.sign(train_ic.reindex(keep)).replace(0, 1.0), axis=1)
    combo_z_aligned = equal_weight_combo(z_aligned)
    combo_sig_aligned = three_state_signal(combo_z_aligned, config.SIGNAL_THRESHOLD)

    bt_combo = run_backtest(combo_sig, price, aopen, config.COST_ONE_WAY)
    combo_start = combo_z.first_valid_index()  # z 分数预热结束、首个真实信号日
    bt_combo = bt_combo.loc[combo_start:]
    bt_combo["nav_net"] = (1 + bt_combo["ret_net"]).cumprod()
    bt_combo["nav_gross"] = (1 + bt_combo["ret_gross"]).cumprod()

    # 波动率目标化
    rv20_ann = volatility(price, 20) * np.sqrt(config.ANNUALIZATION)
    target_vol = config.TARGET_VOL_ANNUAL or annualized_vol(price.pct_change().loc[:config.TRAIN_END])
    pos_vt = vol_targeted_position(combo_sig, rv20_ann, target_vol, config.POSITION_CAP, band=0.1)
    bt_vt = run_backtest(pos_vt, price, aopen, config.COST_ONE_WAY).loc[combo_start:]
    bt_vt["nav_net"] = (1 + bt_vt["ret_net"]).cumprod()
    bt_vt["nav_gross"] = (1 + bt_vt["ret_gross"]).cumprod()

    multi_metrics: dict[str, dict] = {}
    bt_aligned = run_backtest(combo_sig_aligned, price, aopen, config.COST_ONE_WAY).loc[combo_start:]
    bt_aligned["nav_net"] = (1 + bt_aligned["ret_net"]).cumprod()
    bt_aligned["nav_gross"] = (1 + bt_aligned["ret_gross"]).cumprod()
    for name, bt in {"多因子等权": bt_combo, "多因子符号对齐": bt_aligned, "多因子+波动率目标": bt_vt}.items():
        m = performance(bt["nav_net"], bt["ret_net"], bt["trade"])
        m_tr = slice_metrics(bt, None, config.TRAIN_END)
        m_oos = slice_metrics(bt, config.TEST_START, None)
        multi_metrics[name] = {
            "年化收益率_成本后": m["年化收益率"],
            "年化波动率": m["年化波动率"],
            "夏普_成本后": m["夏普比率"],
            "最大回撤": m["最大回撤"],
            "日胜率": m["日胜率"],
            "调仓次数": m["交易次数(调仓)"],
            "训练期年化": m_tr["年化收益率"],
            "训练期夏普": m_tr["夏普比率"],
            "样本外年化": m_oos["年化收益率"],
            "样本外夏普": m_oos["夏普比率"],
        }
    # 买入持有与最佳单因子在多因子同一区间下的对照
    for name in ["买入持有", best_single]:
        bt = single_bt[name].loc[combo_start:]
        m = performance((1 + bt["ret_net"]).cumprod(), bt["ret_net"], bt["trade"])
        m_oos = slice_metrics(bt, config.TEST_START, None)
        tag = f"{name}(同区间)"
        multi_metrics[tag] = {
            "年化收益率_成本后": m["年化收益率"],
            "年化波动率": m["年化波动率"],
            "夏普_成本后": m["夏普比率"],
            "最大回撤": m["最大回撤"],
            "日胜率": m["日胜率"],
            "调仓次数": m["交易次数(调仓)"],
            "训练期年化": np.nan,
            "训练期夏普": np.nan,
            "样本外年化": m_oos["年化收益率"],
            "样本外夏普": m_oos["夏普比率"],
        }
    multi_table = metrics_frame(multi_metrics)

    # 波动率状态分析（用多因子等权策略收益）
    vol_states = {
        f"VOL_{k}": vol_state_analysis(factors[f"VOL_{k}"], fwd["fwd_1"], bt_combo["ret_net"])
        for k in config.VOL_WINDOWS
    }

    # ---------- 年度表现 ----------
    yearly_rows = []
    for name, bt in single_bt.items():
        t = yearly_table(bt)
        t["策略"] = name
        yearly_rows.append(t)
    for name, bt in {"多因子等权": bt_combo, "多因子符号对齐": bt_aligned, "多因子+波动率目标": bt_vt}.items():
        t = yearly_table(bt)
        t["策略"] = name
        yearly_rows.append(t)
    yearly_all = pd.concat(yearly_rows, ignore_index=True)[["策略", "年份", "收益率", "年化波动率", "最大回撤", "夏普比率", "调仓次数"]]

    # ---------- 图表 ----------
    setup_style()
    navs = {n: single_bt[n]["nav_net"] for n in DIRECTION_FACTORS}
    plot_nav_compare(
        navs, single_bt["买入持有"]["nav_net"],
        "单因子策略净值对比（成本后）",
        f"符号规则：因子>0做多、<0做空；t+1开盘成交，单边成本万1；统一起点 {start:%Y-%m-%d}",
        out / "图表",
    )
    compare_navs = {
        "REV_1": single_bt["REV_1"]["nav_net"].loc[combo_start:],
        "MOM_20": single_bt["MOM_20"]["nav_net"].loc[combo_start:],
        "多因子等权": bt_combo["nav_net"],
        "多因子符号对齐": bt_aligned["nav_net"],
    }
    bench_same = single_bt["买入持有"]["nav_net"].loc[combo_start:]
    compare_navs = {k: (v / v.iloc[0]) for k, v in compare_navs.items()}
    bench_same = bench_same / bench_same.iloc[0]
    plot_nav_compare(
        compare_navs, bench_same,
        "多因子策略与单因子策略净值对比（成本后）",
        f"全部净值自多因子起点 {combo_start:%Y-%m-%d} 重置为 1 以保证可比",
        out / "图表", name="02_多因子vs单因子",
    )
    dds = {
        "买入持有": single_bt["买入持有"]["nav_net"].loc[combo_start:] ,
        best_single: single_bt[best_single]["nav_net"].loc[combo_start:],
        "多因子等权": bt_combo["nav_net"],
    }
    dds = {k: (v / v.cummax() - 1) for k, v in dds.items()}
    plot_drawdown(dds, "策略回撤对比（多因子同区间）", "回撤 = 净值/历史峰值 - 1，成本后", out / "图表")

    rolling_ic = {
        "REV_1": factors["REV_1"].rolling(252).corr(fwd["fwd_1"]),
        "MOM_10": factors["MOM_10"].rolling(252).corr(fwd["fwd_1"]),
    }
    full_ic = ic1["IC"]
    plot_ic(rolling_ic, full_ic, "IC 分析", "上：滚动252日IC（时间序列口径）；下：全样本IC，因子×未来1日收益", out / "图表")

    plot_group_returns(
        group_all[group_all["因子"].isin(DIRECTION_FACTORS)],
        "因子分组测试（全样本三分位，事后统计口径）",
        "按因子值分低/中/高三组，柱=组内未来1日收益均值（bp），标注=高-低差异（正值在柱区上方、负值在0轴下方）",
        out / "图表",
    )
    plot_yearly_returns(
        yearly_all[yearly_all["策略"].isin(["买入持有", "REV_1", "MOM_20", "多因子等权"])],
        ["买入持有", "REV_1", "MOM_20", "多因子等权"],
        "分年度收益对比（成本后）",
        "2015/2026 为不完整年度；多因子自 2016-03 起有信号",
        out / "图表",
    )

    # ---------- Excel ----------
    detail = pd.DataFrame(
        {
            "日期": main_df.index,
            "主力合约": main_df["main_code"].values,
            "收盘价(原始)": main_df["close"].values,
            "收盘价(复权)": main_df["adj_close"].values,
            "日收益率": price.pct_change().values,
        }
    )
    fac_reset = factors.reset_index()
    fac_reset.columns = ["日期"] + list(factors.columns)
    fwd_reset = fwd.reset_index()
    fwd_reset.columns = ["日期"] + list(fwd.columns)
    detail = detail.merge(fac_reset, on="日期").merge(fwd_reset, on="日期")

    data_report = (out / "数据检查报告.md").read_text(encoding="utf-8") if (out / "数据检查报告.md").exists() else "未找到数据检查报告，请先运行 scripts/check_quality.py"
    params_text = "\n".join(
        [
            f"{k} = {v}"
            for k, v in config.__dict__.items()
            if not k.startswith("_") and not k.startswith("PROJECT") and k not in ("OUTPUT_DIR",)
        ]
        + [
            "",
            "回测规则：t收盘信号→t+1开盘成交；换仓日收益=旧仓(昨收→今开)+新仓(今开→今收)；",
            f"成本=|仓位变化|×单边成本；夏普=(年化收益-0)/年化波动；年化=252交易日；",
            f"样本划分：训练≤{config.TRAIN_END}，样本外≥{config.TEST_START}；",
            "多因子：方向因子z分数(滚动504日)等权→|z|>0.5开仓；波动率目标=训练期实现波动，带宽0.1。",
        ]
    )
    corr_sheet = corr_train.round(3).reset_index().rename(columns={"index": "因子"})
    vol_sheet = pd.concat(
        [v.assign(因子=k) for k, v in vol_states.items()], ignore_index=True
    )[["因子", "波动状态", "样本天数", "未来1日收益均值(bp)", "未来1日收益标准差(bp)", "策略日收益均值(bp)", "策略分段最大回撤"]]

    write_excel(
        out / "因子回测汇总.xlsx",
        {
            "数据检查": data_report,
            "因子明细": detail,
            "IC汇总": ic_all,
            "分年IC": year_ic.reset_index().rename(columns={"index": "因子"}),
            "IC稳健性_结算价": ic_settle,
            "分组测试": group_all,
            "波动率状态": vol_sheet,
            "单因子回测": single_table,
            "成本敏感性": cost_sens,
            "多因子回测": multi_table,
            "训练期相关矩阵": corr_sheet,
            "年度表现": yearly_all,
            "参数配置": params_text,
        },
    )

    # ---------- 研究结论 ----------
    oos_rows = []
    for name in ["买入持有", best_single, "多因子等权", "多因子符号对齐", "多因子+波动率目标"]:
        src = single_table if name in single_table["策略"].values else multi_table
        row = src[src["策略"].str.replace("(同区间)", "", regex=False) == name]
        if len(row):
            oos_rows.append(
                f"- {name}：样本外年化 {row['样本外年化'].iloc[0]:+.2%}，"
                f"夏普 {row['样本外夏普'].iloc[0]:+.2f}"
            )
    oos_note = "\n".join(
        oos_rows
        + [
            "",
            "样本外期间债市延续牛市但波动加大；结论要点：样本外表现与全样本方向是否一致，"
            "是判断信号是否退化的主要依据，请对照上表阅读，不做单边乐观解读。",
        ]
    )
    cost_sens_note = "单边成本 0→万2"
    conclusion = conclusion_markdown(
        out / "数据检查报告.md",
        ic_all,
        single_table,
        multi_table,
        best_single,
        cost_sens_note,
        oos_note,
        float(rolls["原始跳价"].sum() * 1e4),
        config.TRAIN_END,
        config.TEST_START,
    )
    (out / "研究结论.md").write_text(conclusion + "\n", encoding="utf-8")

    # ---------- 控制台摘要与自检 ----------
    print("=" * 60)
    print("全流程完成。输出目录:", out)
    print(f"样本: {price.index.min():%Y-%m-%d} ~ {price.index.max():%Y-%m-%d} 共 {len(price)} 日")
    print(f"复权对账最大偏差 {dev_bp:.1e} bp；单因子统一起点 {start:%Y-%m-%d}")
    print(f"多因子入选因子: {keep}；起点 {combo_start:%Y-%m-%d}；目标波动 {target_vol:.2%}")
    for f in (out / "图表").glob("*.png"):
        print(" 图表:", f.name)
    print("Excel:", out / "因子回测汇总.xlsx")
    print("结论:", out / "研究结论.md")

    # 数值自检：净值非负、无 inf、夏普有限
    for name, bt in {**single_bt, "多因子等权": bt_combo, "多因子符号对齐": bt_aligned, "多因子+波动率目标": bt_vt}.items():
        assert bt["nav_net"].min() > 0, f"{name} 净值出现非正值"
        assert np.isfinite(bt["ret_net"]).all(), f"{name} 收益出现 inf"
    print("自检通过：净值>0、收益有限。")


if __name__ == "__main__":
    main()
