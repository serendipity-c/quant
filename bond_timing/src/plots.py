# -*- coding: utf-8 -*-
"""图表生成：matplotlib PNG，供工作汇报直接使用。

设计规范（来自 dataviz 方法，适配静态 PNG）：
  - 颜色按「实体」固定映射：同一因子/策略在所有图中同色，不按排名换色；
  - 分类色使用已验证的默认 8 色（蓝橙青黄紫绿…），基准用中性灰虚线；
  - 单轴原则：净值与回撤用上下两个子图，绝不双 y 轴；
  - ≥2 条序列必有图例；线宽 2px；网格浅色只留横向；文字用深灰而非序列色；
  - 有序分组（低/中/高）用单色渐变；正负（IC、收益）用蓝-红发散色，0 为中性灰。
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# ---------- 调色板（dataviz 默认参考实例，light 模式） ----------
CAT_COLOR = {
    "MOM_5": "#2a78d6", "MOM_10": "#eb6834", "MOM_20": "#1baf7a",
    "REV_1": "#eda100", "REV_3": "#e87ba4", "REV_5": "#008300",
    "多因子等权": "#6250d6", "多因子符号对齐": "#e34948", "多因子+波动率目标": "#9c7c46",
    # 升级阶段（P1-P3）：同一色库内按图内实体分配，跨图不冲突即视为不同实体
    "TSMOM_63": "#2a78d6", "TSMOM_126": "#eb6834", "TSMOM_252": "#1baf7a",
    "TSMOM_252跳月": "#eda100", "TSMOM_252动态DM": "#e34948",
    "条件反转_门控": "#1baf7a", "条件反转_波动加权": "#2a78d6",
    "条件反转_门控结算价": "#e87ba4", "CARRY": "#eb6834",
}
BENCH_COLOR = "#55524c"          # 基准：中性深灰
GRID_COLOR = "#e5e4e0"
SPINE_COLOR = "#b8b7b2"
TEXT_COLOR = "#2b2a27"
ORDINAL_3 = ["#86b6ef", "#3987e5", "#1c5cab"]   # 低/中/高 有序三档
DIVERGE_POS, DIVERGE_NEG, NEUTRAL = "#2a78d6", "#e34948", "#8a887f"

FONT_FAMILY = ["Microsoft YaHei", "SimHei", "sans-serif"]


def setup_style() -> None:
    """全局 matplotlib 样式。"""
    plt.rcParams.update(
        {
            "font.sans-serif": FONT_FAMILY,
            "axes.unicode_minus": False,
            "font.size": 11,
            "axes.edgecolor": SPINE_COLOR,
            "axes.labelcolor": TEXT_COLOR,
            "axes.titlecolor": TEXT_COLOR,
            "text.color": TEXT_COLOR,
            "xtick.color": TEXT_COLOR,
            "ytick.color": TEXT_COLOR,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )


def _polish_ax(ax: plt.Axes, grid: bool = True) -> None:
    """去顶右边框、浅色横向网格。"""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if grid:
        ax.grid(axis="y", color=GRID_COLOR, linewidth=0.8)
        ax.set_axisbelow(True)


def save_fig(fig: plt.Figure, out_dir: Path, name: str) -> Path:
    out = out_dir / f"{name}.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out


def plot_nav_compare(
    navs: dict[str, pd.Series],
    bench: pd.Series | None,
    title: str,
    subtitle: str,
    out_dir: Path,
    name: str = "01_单因子净值对比",
    log_scale: bool = False,
) -> Path:
    """净值曲线对比：每条策略固定颜色，图例带期末净值，基准灰虚线。"""
    fig, ax = plt.subplots(figsize=(10, 5.2))
    if bench is not None:
        ax.plot(bench.index, bench.values, color=BENCH_COLOR, lw=1.6, ls="--",
                label=f"买入持有 ({bench.iloc[-1]:.2f})", zorder=1)
    for label, nav in navs.items():
        ax.plot(nav.index, nav.values, color=CAT_COLOR.get(label, "#8a887f"),
                lw=1.8, label=f"{label} ({nav.iloc[-1]:.2f})", zorder=2)
    ax.set_title(title, loc="left", fontsize=13, pad=14, fontweight="bold")
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9.5, color="#6b6963")
    if log_scale:
        ax.set_yscale("log")
    ax.set_ylabel("净值（起点=1）")
    _polish_ax(ax)
    ax.legend(loc="upper left", frameon=False, fontsize=9, ncol=2)
    return save_fig(fig, out_dir, name)


def plot_drawdown(
    dds: dict[str, pd.Series],
    title: str,
    subtitle: str,
    out_dir: Path,
    name: str = "03_策略回撤",
) -> Path:
    """回撤曲线：多策略对比，0 线为参考。"""
    fig, ax = plt.subplots(figsize=(10, 4.6))
    for label, dd in dds.items():
        color = BENCH_COLOR if label == "买入持有" else CAT_COLOR.get(label, "#8a887f")
        ax.plot(dd.index, dd.values * 100, color=color, lw=1.5, label=f"{label} (最深 {dd.min() * 100:.1f}%)")
    ax.axhline(0, color=SPINE_COLOR, lw=1)
    ax.set_title(title, loc="left", fontsize=13, pad=14, fontweight="bold")
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9.5, color="#6b6963")
    ax.set_ylabel("回撤（%）")
    _polish_ax(ax)
    ax.legend(loc="lower left", frameon=False, fontsize=9)
    return save_fig(fig, out_dir, name)


def plot_ic(
    rolling_ic: dict[str, pd.Series],
    full_ic: pd.Series,
    title: str,
    subtitle: str,
    out_dir: Path,
    name: str = "04_IC分析",
) -> Path:
    """IC 图：上=滚动 IC 时间序列，下=全样本 IC 发散条形图。"""
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(10, 7.2), gridspec_kw={"height_ratios": [3, 2]}
    )
    for label, ic in rolling_ic.items():
        ax1.plot(ic.index, ic.values, color=CAT_COLOR.get(label, "#8a887f"), lw=1.6, label=label)
    ax1.axhline(0, color=SPINE_COLOR, lw=1)
    ax1.set_title(title, loc="left", fontsize=13, pad=14, fontweight="bold")
    ax1.text(0, 1.02, subtitle, transform=ax1.transAxes, fontsize=9.5, color="#6b6963")
    ax1.set_ylabel("滚动 252 日 IC")
    _polish_ax(ax1)
    ax1.legend(loc="upper right", frameon=False, fontsize=9)

    vals = full_ic.dropna()
    colors = [DIVERGE_POS if v > 0 else DIVERGE_NEG for v in vals.values]
    ax2.barh(range(len(vals)), vals.values, color=colors, height=0.62)
    ax2.set_yticks(range(len(vals)), vals.index)
    ax2.axvline(0, color=SPINE_COLOR, lw=1)
    ax2.set_xlabel("全样本 IC（因子 × 未来1日收益）")
    # x 轴对称留余量，保证条形端点外的数值标注不被挤出绘图区
    bound = float(np.nanmax(np.abs(vals.values))) * 1.4 or 0.05
    ax2.set_xlim(-bound, bound)
    for i, v in enumerate(vals.values):
        ax2.text(v + (bound * 0.02 if v >= 0 else -bound * 0.02), i, f"{v:+.3f}",
                 va="center", ha="left" if v >= 0 else "right", fontsize=9, color=TEXT_COLOR)
    _polish_ax(ax2)
    fig.tight_layout()
    return save_fig(fig, out_dir, name)


def plot_group_returns(
    group_table: pd.DataFrame,
    title: str,
    subtitle: str,
    out_dir: Path,
    name: str = "05_因子分组收益",
) -> Path:
    """分组测试图：x=因子，低/中/高三组用单色有序三档。"""
    factors = list(group_table["因子"].unique())
    groups = ["低", "中", "高"]
    n = len(factors)
    fig, ax = plt.subplots(figsize=(10, 4.8))
    width = 0.24
    xs = np.arange(n)
    for gi, g in enumerate(groups):
        sub = group_table[group_table["分组"] == g].set_index("因子").reindex(factors)
        ax.bar(xs + (gi - 1) * (width + 0.02), sub["未来收益均值(bp)"].values,
               width=width, color=ORDINAL_3[gi], label=f"{g}组", zorder=2)
    # 高-低差异标注：正值放柱区上方、负值放 0 轴下方，避免与标题/图例冲突
    diff = (
        group_table[group_table["分组"] == "高"].set_index("因子").reindex(factors)["未来收益均值(bp)"]
        - group_table[group_table["分组"] == "低"].set_index("因子").reindex(factors)["未来收益均值(bp)"]
    )
    top = float(np.nanmax(group_table["未来收益均值(bp)"].values))
    top = max(top, 0.1)
    ax.set_ylim(-top * 0.30, top * 1.32)  # 上方给标注留白，下方给负差异留白
    for i, d in enumerate(diff.values):
        y = top * 1.14 if d >= 0 else -top * 0.16
        ax.text(xs[i], y, f"高-低 {d:+.2f}bp", fontsize=8.5, ha="center", color="#6b6963")
    ax.set_xticks(xs, factors)
    ax.axhline(0, color=SPINE_COLOR, lw=1)
    ax.set_title(title, loc="left", fontsize=13, pad=14, fontweight="bold")
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9.5, color="#6b6963")
    ax.set_ylabel("未来1日收益均值（bp）")
    _polish_ax(ax)
    # 图例放图外下方，避免与高柱冲突
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3,
              frameon=False, fontsize=9, title="因子三分位", title_fontsize=9)
    return save_fig(fig, out_dir, name)


def plot_yearly_returns(
    yearly: pd.DataFrame,
    strategies: list[str],
    title: str,
    subtitle: str,
    out_dir: Path,
    name: str = "06_分年度收益",
) -> Path:
    """分年度收益：x=年份，分组条形，策略固定色。"""
    years = yearly["年份"].astype(int).tolist()
    n = len(strategies)
    xs = np.arange(len(years))
    width = 0.72 / n
    fig, ax = plt.subplots(figsize=(10, 4.8))
    for si, s in enumerate(strategies):
        sub = yearly[yearly["策略"] == s].set_index("年份").reindex(years)
        color = BENCH_COLOR if s == "买入持有" else CAT_COLOR.get(s, "#8a887f")
        ax.bar(xs + (si - (n - 1) / 2) * width, sub["收益率"].values * 100,
               width=width * 0.92, color=color, label=s, zorder=2)
    ax.set_xticks(xs, [str(y) for y in years])
    ax.axhline(0, color=SPINE_COLOR, lw=1)
    ax.set_title(title, loc="left", fontsize=13, pad=14, fontweight="bold")
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9.5, color="#6b6963")
    ax.set_ylabel("年度收益率（%）")
    _polish_ax(ax)
    ax.legend(loc="upper left", frameon=False, fontsize=9, ncol=2)
    return save_fig(fig, out_dir, name)
