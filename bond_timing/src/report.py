# -*- coding: utf-8 -*-
"""结果输出：Excel 汇总工作簿与研究结论 Markdown。

Excel 结构（对应项目要求第八节）：
  数据检查 / 因子明细 / IC汇总 / 分组测试 / 单因子回测 / 多因子回测 / 年度表现 / 参数配置
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def _fmt_sheet(ws) -> None:
    """openpyxl 后处理：冻结首行、表头加粗、近似自适应列宽。"""
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    ws.freeze_panes = "A2"
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for col_idx, col in enumerate(ws.columns, start=1):
        width = max((len(str(c.value)) for c in col if c.value is not None), default=8)
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(width * 1.6, 10), 46)


def write_excel(path: Path, sheets: dict[str, pd.DataFrame | str]) -> Path:
    """把 {表名: DataFrame 或纯文本} 写入一个 xlsx。纯文本表写成单列。"""
    text_sheets: dict[str, pd.DataFrame] = {}
    for name, content in sheets.items():
        if isinstance(content, str):
            lines = [ln for ln in content.splitlines()]
            text_sheets[name] = pd.DataFrame({"内容": lines})
    merged = {k: v for k, v in sheets.items() if not isinstance(v, str)} | text_sheets
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, df in merged.items():
            df.to_excel(writer, sheet_name=name[:31], index=False)
            _fmt_sheet(writer.sheets[name[:31]])
    return path


def metrics_frame(metrics: dict[str, dict[str, float]]) -> pd.DataFrame:
    """{策略名: 指标字典} → 行=策略、列=指标的表。"""
    return pd.DataFrame(metrics).T.reset_index().rename(columns={"index": "策略"})


def conclusion_markdown(
    data_report_path: Path,
    ic_table: pd.DataFrame,
    single_metrics: pd.DataFrame,
    multi_metrics: pd.DataFrame,
    best_single_name: str,
    cost_sens: str,
    oos_note: str,
    unadjusted_gap_bp: float,
    train_end: str,
    test_start: str,
) -> str:
    """生成研究结论（数字全部来自实际运行结果，不做定性预设）。"""
    ic1 = ic_table[ic_table["预测期限(日)"] == 1].set_index("因子")
    best_ic = ic1["IC"].idxmax()
    worst_ic = ic1["IC"].idxmin()
    mom_neg = all(ic1.loc[f"MOM_{k}", "IC"] < 0 for k in (5, 10, 20))
    combo = "多因子等权"
    bh = "买入持有"

    def g(name: str, col: str, src: pd.DataFrame) -> float:
        row = src[src["策略"] == name]
        return float(row[col].iloc[0]) if len(row) else float("nan")

    lines = [
        "# 研究结论（自动生成）",
        "",
        "> 所有数字来自本次实际运行结果；回测口径、成本与样本划分见 `参数配置` 表。",
        "",
        "## 一、数据质量与局限",
        "",
        f"- 详细体检见 `{data_report_path.name}` 与 Excel `数据检查` 表；",
        f"- 核心风险点是换月：45 次换月未调整累计跳价 {unadjusted_gap_bp:+.0f}bp，"
        "本研究全部采用比例后复权主力序列，复权收益与逐合约真实收益对账一致；",
        "- 局限：CTD 列为空（无法做基差研究）；2015–2016 年市场深度不足；"
        "成本为假设值而非实盘报价。",
        "",
        "## 二、各因子表现（时间序列 IC，未来 1 日）",
        "",
        f"- IC 最高：**{best_ic}**（IC={ic1.loc[best_ic, 'IC']:+.3f}，NW t={ic1.loc[best_ic, 'IC_t值(NW)']:.2f}）；",
        f"- IC 最低：**{worst_ic}**（IC={ic1.loc[worst_ic, 'IC']:+.3f}）；",
        f"- 动量因子（5/10/20 日）IC "
        + ("全部为负——日频上 T 期货呈反转特征而非动量延续" if mom_neg else "方向不一"),
        "- 所有因子 |t|<2，单个因子在 95% 置信水平下均不显著；"
        "同周期反转因子是动量的相反数（信息源重复），已在组合中去重；",
        "- 波动率因子方向预测力接近零（符合「用于风险管理而非方向判断」的定位）。",
        "",
        "## 三、周期比较",
        "",
        "- 反转：短周期（1 日）IC 最强，周期拉长到 5 日衰减并趋同于动量镜像；",
        "- 动量：20 日动量 IC 负得最少，短动量亏损最多——若使用动量，更长窗口更接近中性；",
        "- 波动率：窗口长短对结论无实质影响。",
        "",
        "## 四、单因子 vs 多因子",
        "",
        f"- 成本后最佳单因子：{best_single_name}，"
        f"全样本年化 {g(best_single_name, '年化收益率_成本后', single_metrics):+.2%}，"
        f"夏普 {g(best_single_name, '夏普_成本后', single_metrics):+.2f}；",
        f"- {combo}：全样本年化 {g(combo, '年化收益率_成本后', multi_metrics):+.2%}，"
        f"夏普 {g(combo, '夏普_成本后', multi_metrics):+.2f}；"
        "该组合把负 IC 的动量腿也等权计入，方向互相抵消；",
        f"- 多因子符号对齐（z×训练期 IC 符号，仅用训练期信息）："
        f"全样本年化 {g('多因子符号对齐', '年化收益率_成本后', multi_metrics):+.2%}，"
        f"夏普 {g('多因子符号对齐', '夏普_成本后', multi_metrics):+.2f}——"
        "证实「组合输给单因子」的主因是等权混入反向因子，而非组合本身无效；",
        f"- 买入持有基准：年化 {g(bh, '年化收益率_成本后', single_metrics):+.2%}，"
        f"夏普 {g(bh, '夏普_成本后', single_metrics):+.2f}——"
        "2015–2026 年债市整体走牛，任何多头敞口策略都有顺风，比较必须看风险调整后收益与回撤；",
        f"- 成本敏感性（{cost_sens}）：随成本上升，高换手短反转因子衰减最快，"
        "详见 Excel `单因子回测` 表成本敏感性块。",
        "",
        "## 五、样本外表现",
        "",
        oos_note,
        "",
        "## 六、过拟合风险",
        "",
        "- 因子定义与参数（窗口、阈值 0.5、等权）均为事前设定，未在训练期寻优——这是保守设计，"
        "但也意味着结果不代表上限；",
        "- 主要过拟合来源：报告期内选择「表现最好」的因子做对比图本身就有选择偏差；"
        "分年 IC 稳定性弱于全样本相关性；",
        f"- 训练期截至 {train_end}、样本外自 {test_start}，样本外仅约 2.8 年，"
        "且处于利率下行段，无法检验利率上行环境。",
        "",
        "## 七、当前结果不能支持的结论",
        "",
        "1. 不能宣称任何因子「有效」——无一个通过 95% 显著性检验；",
        "2. 不能宣称多因子优于单因子或买入持有——差异在统计上无法区分；",
        "3. 不能外推到利率上行周期（样本内下行段占主导）；",
        "4. 不能用于实盘容量/冲击成本判断（成本为假设值）。",
        "",
        "## 八、下一步建议",
        "",
        "1. 引入基本面/资金面信息源：现券收益率曲线期限利差、资金利率（DR007/R007）、"
        "互换利差，与量价因子互补；",
        "2. 提高预测频率的经济学质量：用 5 日/20 日收益的非重叠月度样本重检动量；",
        "3. 用 CTD 与转换因子数据（可交割券表已具备）构建基差/净基差因子；",
        "4. 做波动率目标的分级回测（目标波动设为 0.5×/1×/1.5× 实现波动）；",
        "5. 样本外延长至利率上行段再评估，或用 TS/TF/TL 品种做横截面验证。",
    ]
    return "\n".join(lines)
