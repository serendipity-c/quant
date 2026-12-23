# -*- coding: utf-8 -*-
"""量化策略体系整理与工作总结（策略组交接文档）- Word 版。

用途：把三个项目体系（systemQuant 平台 / 四池复现工具包 / 自研研究闭环）中
已有策略与本人完成/交付的策略整理成一份团队共享的交接文档。
所有数字均来自仓库内可复现的脚本与结果文件（csv / report.md / HTML 报告）。
运行：python scripts/make_strategy_handover_docx.py
"""
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

OUT = r"D:\quant_learning\output\word\量化策略体系整理与工作总结_陈兆祺_202610.docx"

DARK = RGBColor(0x1F, 0x38, 0x64)
GRAY = RGBColor(0x59, 0x59, 0x59)
TEXT = RGBColor(0x11, 0x11, 0x11)
FILL = "1F3864"


def set_font(run, size, bold=False, color=TEXT):
    run.font.name = "等线"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "等线")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return run


def para(doc, before=0, after=4, line=1.25, align=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = line
    if align is not None:
        p.alignment = align
    return p


def body(doc, text, before=0, after=4):
    p = para(doc, before, after)
    set_font(p.add_run(text), 10.5)
    return p


def bullet(doc, text, bold_head=None, after=2):
    p = para(doc, after=after)
    p.paragraph_format.left_indent = Cm(0.5)
    set_font(p.add_run("• "), 10.5)
    if bold_head:
        set_font(p.add_run(bold_head), 10.5, bold=True)
    set_font(p.add_run(text), 10.5)
    return p


def bottom_border(p, color="1F3864", sz="6"):
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), sz)
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), color)
    pBdr.append(bottom)
    pPr.append(pBdr)


def h1(doc, title):
    p = para(doc, before=14, after=6)
    set_font(p.add_run(title), 14, bold=True, color=DARK)
    bottom_border(p, sz="12")
    return p


def h2(doc, title):
    p = para(doc, before=8, after=4)
    set_font(p.add_run(title), 12, bold=True, color=DARK)
    return p


def shade(cell, hexfill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), hexfill)
    tcPr.append(shd)


def set_cell(cell, text, size=9, bold=False, color=TEXT, align=None):
    cell.paragraphs[0].text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.line_spacing = 1.05
    if align is not None:
        p.alignment = align
    set_font(p.add_run(str(text)), size, bold=bold, color=color)


def repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)


def add_table(doc, headers, rows, size=9, aligns=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]
        set_cell(c, h, size=size, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
        shade(c, FILL)
    repeat_header(t.rows[0])
    for r in rows:
        cells = t.add_row().cells
        for i, v in enumerate(r):
            al = aligns[i] if aligns else None
            set_cell(cells[i], v, size=size, align=al)
    para(doc, after=2)
    return t


C = WD_ALIGN_PARAGRAPH.CENTER
L = WD_ALIGN_PARAGRAPH.LEFT

doc = Document()
for sec in doc.sections:
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin = sec.bottom_margin = Cm(2.0)

# ---------------- 封面标题 ----------------
p = para(doc, before=6, after=2, align=C)
set_font(p.add_run("量化策略体系整理与工作总结"), 20, bold=True, color=DARK)
p = para(doc, after=2, align=C)
set_font(p.add_run("——策略清单、口径与交接说明（策略组共享文档）"), 12, color=GRAY)
p = para(doc, after=10, align=C)
set_font(p.add_run("整理人：陈兆祺 ｜ 2026 年 10 月 ｜ 覆盖体系：systemQuant 平台 · 四池复现工具包 · 自研研究闭环"), 9.5, color=GRAY)
bottom_border(p, sz="12")

# ---------------- 一、文档说明 ----------------
h1(doc, "一、文档说明")
body(doc, "本文档整理我在量化策略相关三个项目体系中经手/交付的全部策略与研究成果，供策略组共享与交接使用。按「体系中已存在的策略（盘点对象）」与「我完成/交付的策略（工作内容）」两条线组织，全部绩效数字来自仓库内可复现的脚本与结果文件，文中标注了数据位置，接手同事可直接复核或重跑。")
bullet(doc, "e:\\systemQuant：公司回测平台（Go 后端 + Python 引擎），含平台自带官方因子库/策略库，以及我交付的因子 DSL、8 个研究因子与在研的模拟盘选型工作。", bold_head="体系一 ")
bullet(doc, "e:\\jiahao：四池（沪深300/中证500/中证1000/中证2000）多因子选股策略复现工具包，基于 QuantaAlpha 因子体系与 QP 回测引擎。", bold_head="体系二 ")
bullet(doc, "d:\\quant_learning：自研多因子研究闭环（PIT 数据层 → 因子复现 → 回测 → 风险归因 → 样本外验证 → 机器学习因子），是上述交付的研究底座。", bold_head="体系三 ")

# ---------------- 二、策略总索引 ----------------
h1(doc, "二、策略总索引")
add_table(
    doc,
    ["体系", "策略 / 交付物", "池 · 频率", "关键结果", "状态"],
    [
        ["systemQuant", "官方策略库 4 条（official_strategies）", "四池 · 月频", "宣称年化 13.5%~20.0%", "平台已有，仅展示不可回测"],
        ["systemQuant", "官方因子库 15 因子（official_factors）", "全池", "ICIR 区间 0.08~0.18", "平台已有，仅展示"],
        ["systemQuant", "基础因子库 7 因子 + 默认策略模板", "全A · 月频", "turn_1m 等基础字段因子", "平台已有，可回测"],
        ["systemQuant", "因子 DSL 引擎 + czq 8 研究因子", "沪深300 · 日频", "三处同步注册，已合 develop", "我交付（2026-08）"],
        ["systemQuant", "v0→v0.5 策略迭代与消融体系", "中证1000 · 5~20日", "BP+波动率双策略腿", "在研，结果目录已清理"],
        ["systemQuant", "模拟盘选型 Stability Bake-off（10 候选）", "中证1000 · 月频", "无候选跑赢基准，bp_full 相对最稳", "在研，脚本未提交"],
        ["四池复现", "沪深300 八因子策略", "沪深300 · 20日", "年化 9.9% / 超额 +11.6% / IR 1.36", "我完成（复现交付）"],
        ["四池复现", "中证500 七因子策略", "中证500 · 20日", "年化 22.6% / 超额 +16.6% / IR 1.54", "我完成（复现交付）"],
        ["四池复现", "中证1000 八因子策略", "中证1000 · 20日", "年化 30.3% / 超额 +24.3% / IR 1.71", "我完成（复现交付）"],
        ["四池复现", "中证2000 五因子策略", "中证2000 · 10日", "年化 60.4% / 超额 +31.5% / 夏普 2.33", "我完成（复现交付）"],
        ["自研闭环", "3 因子等权合成多空策略", "沪深300 · 月频", "样本内夏普 0.82 → 样本外 -0.49（风格轮动）", "我完成（研究结论）"],
        ["自研闭环", "ML 机器学习因子策略（walk-forward）", "沪深300 · 月频", "样本外 IC 七年为正，夏普 1.16", "我完成（研究结论）"],
        ["自研闭环", "8 因子风险模型与组合归因", "沪深300 · 日频", "选股占比 73%→48.7% 修正", "我完成（支撑诊断）"],
        ["自研闭环", "30 因子计分板（周度自动化）", "沪深300 · 日频", "IC/OOS/回测 11 维统一输出", "我完成（持续运行）"],
    ],
    size=8.5,
)

# ---------------- 三、systemQuant 平台 ----------------
h1(doc, "三、systemQuant 平台（公司项目，e:\\systemQuant）")

h2(doc, "3.1 平台已有策略盘点（非我交付，交接基础）")
body(doc, "官方策略库 official_strategies 共 4 条（backend/database/seeds/official_strategies.sql），统一配置为 Top-50 等权、月度调仓、回测期 2020-01~2024-06，指标为宣称值（非本仓库引擎复现）：")
add_table(
    doc,
    ["策略", "池", "因子数", "宣称年化", "夏普", "最大回撤", "状态"],
    [
        ["official_csi300_7factor", "沪深300", "7", "13.5%", "1.35", "-18.2%", "仅展示"],
        ["official_csi500_7factor", "中证500", "7", "16.5%", "1.48", "-20.5%", "仅展示"],
        ["official_csi1000_8factor", "中证1000", "8", "20.0%", "1.55", "-22.8%", "仅展示"],
        ["official_csi2000_5factor", "中证2000", "5", "18.0%", "1.42", "-21.5%", "仅展示"],
    ],
    size=9,
    aligns=[L, C, C, C, C, C, C],
)
body(doc, "官方因子库 official_factors 入库 15 条（factor_001~015，宣称 16 个，第 16 个 UpgradeForecast_PctChg_Momentum_5D 因需分析师评级数据未入库），类别覆盖动量反转/量能/资金流/低波/隔夜等，来源为 QuantaAlpha 因子库经 ICIR 筛选；前端明确标注「仅用于展示，回测引擎尚未实现公式」。可回测的基础因子库 FACTOR_LIBRARY 原有 7 个字段级因子：turn_1m（默认策略首个因子）、amount_1m、volume_1m、volatility_1m、price_bias_20_60、float_mcap、total_mcap；默认策略模板为全A池/000300.SH 基准、Top-50 等权、月度调仓、zscore+winsorize、T_CLOSE→NEXT_OPEN。")

h2(doc, "3.2 我交付：因子 DSL 引擎与 8 个研究因子（已合并 develop）")
body(doc, "czq 分支三笔提交（65c5d1c / 4e78371 / c3d03d3，2026-08-25，均已合入 develop=fe75427）：①因子表达式 DSL（AST 白名单求值器，RANK / TS_STD / TS_MEAN / TS_ZSCORE / DELAY 等算子）；②8 个研究因子三处同步注册（引擎 czq_factors.py / 后端 backtest.go dslCatalog / 前端 strategyStore.js），由 TestCzqFactorRegistry 漂移守卫（读 Go 源码）锁定表达式逐字一致；③评估流水线 run_czq_factor_eval.py 在生产路径复验 IS/OOS IC 符号全部一致；④文档 docs/factor-evidence.md。DSL 是官方因子库缺失的执行层——官方 16 因子仅展示不可执行，我们的 DSL 补上了这一层。")
body(doc, "8 因子筛选标准：|ICIR| ≥ 0.13、OOS IC 与 IS IC 同号、家族分散、优先低换手；研究口径为沪深300 PIT、2015-01~2026-06、日频 Rank IC：")
add_table(
    doc,
    ["因子 ID", "中文名", "家族", "方向", "IC", "ICIR", "OOS IC", "年换手(倍)"],
    [
        ["czq_volume_spike_control", "量能异动控制", "量能", "高", "+0.029", "0.198", "+0.025", "43.0"],
        ["czq_vol_zscore_20d", "成交量 Z 分数", "量能", "低", "-0.030", "-0.206", "-0.023", "38.7"],
        ["czq_overnight_rev_conflict", "隔夜反转冲突", "隔夜", "低", "-0.025", "-0.189", "-0.014", "1.7"],
        ["czq_abnormal_vol_rev", "异常量反转", "量价交互", "高", "+0.027", "0.184", "+0.023", "42.7"],
        ["czq_six_month_overnight", "六月隔夜动量", "隔夜动量", "高", "+0.016", "0.143", "+0.020", "12.5"],
        ["czq_neg_ret_vol_dev", "负收益量偏离", "量价交互", "高", "+0.016", "0.140", "+0.020", "4.7"],
        ["czq_mom_short_rev_rank", "12月/1月短期反转排名", "动量反转", "高", "+0.024", "0.132", "+0.020", "31.3"],
        ["czq_intraday_range_vol", "252日日内振幅波动", "低波动", "低", "-0.032", "-0.132", "-0.036", "17.2"],
    ],
    size=8.5,
    aligns=[L, L, C, C, C, C, C, C],
)
body(doc, "生产路径复验结果见 backtest_log/czq_factor_eval/czq_factor_eval_summary.csv（抽查 3 因子 × h=1/5，IS/OOS 符号与注册表全部一致）。已知重叠：官方 factor_003 Six_Month_Overnight_Momentum 与 czq_six_month_overnight 为同一因子（126 日隔夜动量），映射待与团队对齐。", after=6)

h2(doc, "3.3 在研：v0→v0.5 策略迭代与消融体系")
body(doc, "中证1000 池上的策略版本迭代，脚本在 engine/ 根目录。注意：backtest_log/ 下 v02-v05 对应结果目录已被清理（目录整体 gitignore），数值指标需重跑脚本复现，下表为各版本配置：")
add_table(
    doc,
    ["版本", "核心配置", "脚本"],
    [
        ["v0", "五因子家族感知评分、等权、Top-50、5 日调仓；TopN{30,50,100}×间隔{5,10,20} 稳健性矩阵", "run_v0_robustness_matrix.py"],
        ["v0.1", "叠加申万 L1 行业约束消融（上限 = max(10%, 行业浮动权重+10pp)）", "run_v02_industry_constraint_ablation.py 等"],
        ["v0.2", "冻结 csi1000_v02_frozen，2025/2026H1 冻结复核拒绝策略漂移；加权/缓冲/权重带消融", "run_v02_frozen_holdout.py 等"],
        ["v0.3", "持仓风险、市值分层消融", "run_v03_holding_risk_ablation.py 等"],
        ["v0.4", "单因子×市值分层筛选，产出双策略腿：BP（最小 30% 市值段）+ VOLATILITY_3M（中段 30-70），各 50% 资金", "run_v04_single_factor_screen.py 等"],
        ["v0.5", "BP 改全中证1000 + VOLATILITY_3M 维持中段；TopN×间隔调参矩阵（参照 Top70/10d）", "run_v05_frozen_holdout.py 等"],
    ],
    size=9,
    aligns=[C, L, L],
)

h2(doc, "3.4 在研：模拟盘稳定盈利选型（Stability Bake-off）")
body(doc, "目标口径（与 leader 对齐）：中证1000 池、跑赢基准 000852.SH 即算赢，按稳定性指标（月度超额胜率、Calmar、最差月份）排序而非总收益。统一协议：中证1000 PIT / 2021-01~2026-06 / 月频 T+1 次日开盘 / 万3+印花+0.1% 滑点 / Top-50 等权。10 个候选全期结果（backtest_log/stability_bakeoff/report.md，基准区间年化约 +3.9%）：")
add_table(
    doc,
    ["候选", "年化", "最大回撤", "Calmar", "月度超额胜率", "备注"],
    [
        ["bp_full", "+2.2%", "-30.7%", "0.070", "43.9%", "按 Calmar 排第一"],
        ["v05_dual（还原冻结 v0.5）", "+1.1%", "-30.1%", "0.038", "48.5%", "双腿各 50%"],
        ["lowvol_full", "+1.0%", "-29.7%", "0.034", "50.0%", "低波动单因子"],
        ["bp_full_trend", "+0.9%", "—", "0.031", "—", "MA60 趋势仓位"],
        ["bp_vol_combo", "+0.1%", "—", "—", "—", "BP+波动率组合"],
        ["v05_dual_trend", "+0.1%", "—", "—", "—", "MA60 趋势仓位"],
        ["lowvol_mid3070", "+0.1%", "—", "—", "—", "中段市值低波"],
        ["czq8（8 个 DSL 因子）", "-0.7%", "-42.9%", "-0.017", "54.5%", "胜率最高，换手 2.1 倍"],
        ["lowvol_mid3070_trend", "-0.8%", "—", "—", "—", "MA60 趋势仓位"],
        ["czq8_trend", "-2.1%", "—", "—", "—", "末位"],
    ],
    size=9,
    aligns=[L, C, C, C, C, L],
)
bullet(doc, "无任何候选跑赢基准，未绑定任何策略上模拟盘；bp_full 相对最稳（Calmar 第一）。", bold_head="结论：")
bullet(doc, "2021-2023 段多数候选正超额（+4~+10%/年）；2024-2026H1 全体 -18~-23%/年——政策驱动的指数牛市中选股不加分、踏空 beta 致命，月频多因子多头在该市场状态做不到稳定跑赢。", bold_head="分段：")
bullet(doc, "MA60 趋势叠加无效（急跌砍不掉、反弹拖累）。引擎两处配套修复（persistence.py NaN→null、data/engine.py 流动性单位错位防护）与 run_stability_bakeoff.py 尚未提交。", bold_head="其他：")

h2(doc, "3.5 交接注意事项（systemQuant）")
bullet(doc, "改 DSL 因子必须同步三处（engine/src/alpha/czq_factors.py 为单一事实源 / backend/handlers/backtest.go dslCatalog / frontend/src/data/strategyStore.js），Go 白名单不匹配会静默回退默认 turn_1m 策略；改完跑 python -m pytest engine/tests -q（unittest 收集不到 pytest 用例）。", bold_head="三处同步契约：")
bullet(doc, "Go 工具链在 ~/gotc/go（1.27.0），构建需 GOPROXY=https://goproxy.cn,direct；数据在 E:\\systemQuant\\data\\market_data\\（10G，2005-2026 全A 月度 CSV + 预计算因子面板 csi1000_v04_single_factor_scores.csv 含 BP/EP/SP/TURNOVER_1M/VOLATILITY_3M + 指数成分 PIT）。", bold_head="环境：")
bullet(doc, "run_stability_bakeoff.py、engine/src/persistence.py、engine/src/data/engine.py 三处本地改动未提交；v02-v05 结果目录已清理需重跑。", bold_head="未提交内容：")

# ---------------- 四、四池多因子策略复现 ----------------
h1(doc, "四、四池多因子选股策略复现（e:\\jiahao，QuantaAlpha 体系）")

h2(doc, "4.1 方法论与回测规则")
body(doc, "工作流：单因子研究报告（HTML）→ ICIR 筛选（ICIR≥0.10、换手<50%、贪心去相关阈值 0.65、最多 8 个）→ 组合回测 → Walk-forward → LOO 归因 → 图文 HTML 报告。组合构建四池统一：因子逐日截面 rank → ICIR 加权合成打分（权重 = ICIR/ΣICIR，全样本一次估计锁定）→ 市值+行业中性化 → 等权持有 Top-50 → 微调仓阈值（持仓仍在 Top-100 不强制卖出）。")
body(doc, "QP 回测引擎已建模 A 股交易规则：T+1、涨跌停分档（主板±10%/科创创业±20%/北交所±30%）、停牌、100 股整手、成本（买 0.028%/卖 0.078% 含印花税 0.05%）、T+1 开盘价成交、成分股 point-in-time。")

h2(doc, "4.2 四池策略绩效（均为成本后）")
add_table(
    doc,
    ["池", "因子数", "调仓", "回测区间", "年化", "超额", "夏普", "IR", "最大回撤", "月胜率", "年换手"],
    [
        ["沪深300", "8", "20日", "2021-01~2026-06", "9.9%", "+11.6%", "0.65", "1.36", "-21.8%", "~54%", "~583%"],
        ["中证500", "7", "20日", "2021-01~2026-06", "22.6%", "+16.6%", "1.19", "1.54", "-24.2%", "~63%", "~851%"],
        ["中证1000", "8", "20日", "2021-01~2026-06", "30.3%", "+24.3%", "1.44", "1.71", "-21.5%", "~66%", "~952%"],
        ["中证2000", "5", "10日", "2024-01~2026-06", "60.4%", "+31.5%", "2.33", "1.20", "-14.7%", "~86%", "~1570%"],
    ],
    size=8.5,
    aligns=[C, C, C, C, C, C, C, C, C, C, C],
)
bullet(doc, "Walk-forward 超额：300 池 13.3%/IR 1.66，500 池 12.3%，1000 池 22.6%/IR 1.57（几乎无衰减），2000 池 27.1%；2022 熊市四池超额全部为正。", bold_head="稳健性：")
bullet(doc, "中证2000 指数 2024 年才发布，主回测 2024-01 起，2021-2023 用 PIT 近似小微盘池做跨 regime 验证（超额 +28.3%）；30bps 滑点后超额仍 +21.4%；方法论修复 5 类缺陷后超额从 52.7% 修正至 31.5%（去伪）。容量上限约 1 亿元（报告自述最硬边界）。", bold_head="中证2000 特别说明：")

h2(doc, "4.3 各池因子清单（以报告「权重分配」表与 README 因子清单为准）")
bullet(doc, "UpgradeForecast_PctChg_Momentum_5D 盈利预测上调动量（20.6%）、ReturnStability_Minus_VolumeSpike 收益稳定性-放量冲击（16.8%）、Triple_Catalyst_Reversal_Score 三重催化剂反转（12.9%）、OvernightIntraday_Divergence 隔夜日内背离（12.4%）、Bullish_Volume_Divergence_5D 看涨量价背离（9.6%）、Six_Month_Overnight_Momentum 六月隔夜动量（9.5%）、Multi_Horizon_Correlation_Weighted_Momentum_Reversal 多周期相关加权动量反转（9.3%）、FlowValue_Alignment_Rank_Product_20D 资金流×价值对齐（8.9%）。定位：中大资金稳健型增强。", bold_head="沪深300（8 因子，ICIR 加权）：")
bullet(doc, "ReturnStability_Minus_VolumeSpike（21.9%）、Abnormal_Volume_Reversal_Momentum_Factor 异常成交量反转动量（15.5%）、Extreme_Loss_and_Volume_Surge 极端亏损放量（15.1%）、Triple_Catalyst_Reversal_Score（14.3%）、QualityReversal_MF_Interaction 质量反转×资金流（11.8%）、Six_Month_Overnight_Momentum（10.7%）、MaxMin_Asymmetry_Negative_Rank_20D 高低点不对称负向排名（10.7%）。", bold_head="中证500（7 因子）：")
bullet(doc, "ReturnStability_Minus_VolumeSpike（ICIR 0.370）、Volume_Spike_Control_Factor 量价冲击控制（0.305）、QualityReversal_MF_Interaction（0.251）、Extreme_Loss_and_Volume_Surge（0.228，regime 依赖保留）、Triple_Catalyst_Reversal_Score（0.209）、Momentum_TailRank_20_60 动量尾端排名（0.202）、Six_Month_Overnight_Momentum（0.202）、Multi_Horizon_Correlation_Weighted_Momentum_Reversal（0.190）。", bold_head="中证1000（8 因子）：")
bullet(doc, "ReturnStability_Minus_VolumeSpike、Multi_Horizon_Correlation_Weighted_Momentum_Reversal、Six_Month_Overnight_Momentum、FlowValue_Alignment_Rank_Product_5D 资金流×价值、LowVol_252D_Zscore 低波动；定稿剔除 OvernightIntraday_Divergence（两段一致拖累）。定位：小资金高收益型，与其余三池互补。", bold_head="中证2000（5 因子）：")

h2(doc, "4.4 工具包使用与已知问题")
body(doc, "主回测脚本 scripts/run_selected_portfolio_qp.py：读取 --sel-dir 下单因子报告文件名作为因子名 → 在 daily_pv.h5 上计算因子值 → 逐日截面 rank → ICIR 加权合成 → 调 QP 引擎出可交易净值。关键参数：--pool / --factors / --dedup 0.9 / --weight icir|equal / --rebal auto / --max-holdings 50 / --walk-forward --wf-window 252 / --loo --loo-split 20240101 / --slippage-sweep / --live。报告生成器 generators/（gen_csi300.py 等）读 plot_data_*.json + report_data_*.json + nav_*.csv 内嵌 SVG 生成 HTML。")
bullet(doc, "CSI300/CSI500 报告内「最终 N 因子+LOO」表格是 CSI1000 模板的残留（因子名单错位），权威名单以各自「权重分配」表和 README 因子清单为准；CSI1000 报告因子表中英文名拼接有乱码；results_summary.txt 为空文件（0 字节）。", bold_head="已知问题：")

# ---------------- 五、自研研究闭环 ----------------
h1(doc, "五、自研多因子研究闭环（d:\\quant_learning）")

h2(doc, "5.1 数据层：PIT 动态股票池")
body(doc, "2015-2026 沪深300 point-in-time 动态股票池：用 index_weight 月度快照 + searchsorted 展开成逐日成员表，668 只历史成分股并集、约 230 万行日行情，消除幸存者偏差；基本面数据（daily_basic + 财报）按公告日 PIT 前填。任何因子、标签、beta 都在完整历史上计算，避免成分股变更截断滚动窗口。")

h2(doc, "5.2 因子层：30 因子复现与统一计分板")
body(doc, "自研因子表达式 DSL（与 systemQuant 交付同源），从 QuantaAlpha 因子库复现 30 个量价因子（动量/反转/波动率/流动性/量价关系/行为金融 6 大家族），Rank IC 方向与库一致率 100%。检验体系：日频 Rank IC / ICIR / t 值、样本切分（IS 至 2023-12-31，OOS 2024-01 起）、非重叠标签、行业/市值/β 多重中性化。计分板脚本 backtest/20_all_factor_scoreboard.py 把 4 类因子（30 库因子 / 3 alpha 因子 / ML 因子 / 8 风格因子）放到同一张表（IC、t 值、IC 胜率、OOS IC、年化、夏普、回撤、换手、实现 β 共 11 维），沉淀为周度自动化跑批，产出 research_results/scoreboard_*.csv。")

h2(doc, "5.3 策略一：3 因子等权合成多空策略")
body(doc, "因子相关性分析（因子值相关 + IC 序列相关）识别出波动率家族（5 因子相关 0.4~0.76 实为同一信号），选出 3 个低相关代表（低波动、量价背离、短期反转，两两相关 < 0.12）。回测口径：月频调仓、5 分组多空、β 中性（做空腿按 β 比缩放）、万5 单边成本：")
add_table(
    doc,
    ["组合", "年化(IS)", "夏普(IS)", "最大回撤(IS)", "夏普(OOS)"],
    [
        ["LowVol_252D 单因子", "8.3%", "0.69", "-28.1%", "-0.42"],
        ["等权合成（3 因子）", "10.4%", "0.82", "-24.9%", "-0.49"],
        ["IC 加权合成", "9.6%", "0.80", "-27.1%", "-0.59"],
    ],
    size=9,
    aligns=[L, C, C, C, C],
)
body(doc, "样本外（2024-01~2026-06）夏普转负，但逐年拆解 + 风险模型归因定位为「押错风格」而非因子失效：动量（IS -5.7% → OOS +8.4%）、波动率（-5.8% → +3.8%）、市场 β（-3.4% → +10.5%）三个风格在样本外同时反转，而组合本质是「低波动 + 反动量 + 低 beta」的集中押注。")

h2(doc, "5.4 策略二：ML 机器学习因子策略（walk-forward）")
body(doc, "特征 30 个量价因子 + 基本面扩展，标签未来 5 日收益，模型 HistGradientBoosting / LightGBM，时间序列切分 + walk-forward 逐年重训（只用过去预测未来）。单次切分样本外 IC 0.055（线性 0.031，提升 76%）；walk-forward 样本外 IC 2020-2026 七年全部为正（+0.026~+0.066，合并 0.0445），且在传统因子反转的 2025-2026 依然为正。")
add_table(
    doc,
    ["口径", "OOS IC", "OOS ICIR", "年化", "夏普", "最大回撤", "区间"],
    [
        ["ML 因子（walk-forward）", "0.031", "0.239", "13.9%", "1.16", "-21.2%", "2020~2026.06"],
        ["ML 因子（近期段）", "—", "—", "—", "0.21", "—", "2024~2026.06"],
        ["传统 3 因子合成（对照）", "—", "—", "-7.0%", "-0.49", "-28.8%", "2024~2026.06"],
    ],
    size=9,
    aligns=[L, C, C, C, C, C, C],
)
body(doc, "核心价值：ML 用 30 因子 + 每年重训获得「适应性」——传统静态因子在风格轮动中失效，ML 因子样本外不掉反升。")

h2(doc, "5.5 风险模型与组合归因")
body(doc, "8 因子风格风险模型（5 量价 + 3 基本面：β/规模/动量/波动率/流动性/价值/成长/杠杆），日频横截面回归取纯因子收益，并叠加申万一级行业哑变量实现行业+风格联合中性。组合归因对比（2015-2024 样本内）：5 因子口径选股占比 73.0%，8 因子口径修正为 48.7%——原「选股」里约 24% 收益实为价值因子贡献，实证「纯 alpha 是相对于风险模型而言的，模型越完整，alpha 越少、越真实」。")

h2(doc, "5.6 核心研究结论")
for t in [
    "IC ≠ 钱：IC 衡量全截面排序能力，回测衡量两端交易收益，两者可能错位（IC 最高因子的夏普反而最低）。",
    "中性化是删信息：删掉的是「噪声」还是「钱」取决于要赚哪部分收益。",
    "公开因子必然衰减：真实逻辑因子被定价、数据挖掘因子靠运气，样本外都难持久（因子库 175 个因子无一 |IC| ≥ 0.05）。",
    "「暂时失效」与「永久死亡」无法事前区分：只能靠分散与风险模型监控对冲。",
    "ML 的价值是「适应性」而非「魔法」：不是超高 alpha，而是风格轮动中比静态因子稳健。",
]:
    bullet(doc, t)

# ---------------- 六、口径对照与交接要点 ----------------
h1(doc, "六、口径对照与交接要点")
h2(doc, "6.1 三体系回测口径对照（避免跨体系直接比数字）")
add_table(
    doc,
    ["维度", "自研闭环（quant_learning）", "四池复现（QP 引擎）", "systemQuant bake-off"],
    [
        ["股票池", "沪深300 PIT（2015-2026）", "四池 PIT", "中证1000 PIT（2021-2026H1）"],
        ["频率", "月频", "20 日（CSI2000 为 10 日）", "月频 T+1 次日开盘"],
        ["组合构建", "5 分组多空 + β 中性", "Top-50 等权多头 + 微调仓阈值", "Top-50 等权多头"],
        ["成本假设", "万5 单边 × 双边换手", "买 0.028% / 卖 0.078%（含印花税）", "万3 + 印花 + 0.1% 滑点"],
        ["基准", "无（多空绝对收益）", "各池指数本身", "000852.SH 价格指数（区间年化约 +3.9%）"],
        ["IC 口径", "日频 Rank IC × future_return1", "日频 Rank IC（ICIR 加权合成）", "同左（沿自研口径）"],
        ["IS/OOS 切分", "2023-12-31", "LOO split 2024-01-01", "分段 2021-23 vs 2024-26H1"],
    ],
    size=8.5,
    aligns=[C, L, L, L],
)
h2(doc, "6.2 下一步计划（顺延当前工作）")
for t in [
    "bake-off 第二轮：① 面板剩余因子 EP/SP/TURNOVER_1M 筛查，找 2024-26H1 有效的因子；② 改结构为指数贴合核心 + Alpha 卫星；③ 与官方策略自称 18-22% 年化对账（服务器取 frozen_v05.yaml 与官方回测配置核对口径）。",
    "选出策略后注册为 active 策略（P0 契约校验）→ 绑定模拟盘 → 定熔断标准（回撤 >12% 暂停复审）。",
    "tick 高频路线：行情清洗管线（乱序重组/快照对齐/涨跌停与集合竞价标记）→ 高频因子初筛（日内动量/日内波动/量价冲击）→ ML 高频特征入模对比。",
    "周度记分板持续跑批，按漂移给出入库/观察/淘汰建议；行业版本映射表（带时间戳的申万分类）待建立。",
]:
    bullet(doc, t)
h2(doc, "6.3 主要文件位置索引")
for t in [
    "systemQuant：engine/src/alpha/czq_factors.py（8 因子注册表=事实源）、engine/run_czq_factor_eval.py、engine/run_stability_bakeoff.py、backtest_log/stability_bakeoff/report.md、docs/factor-evidence.md、docs/PROJECT_MAP.md（三处同步契约）。",
    "四池复现：e:\\jiahao 下四份 CSI*_图文报告.html、四池复现工具包/scripts/run_selected_portfolio_qp.py、generators/、data/factors_CSI*.txt；单因子报告在 e:\\jiahao\\CSI1000(1)\\CSI1000\\。",
    "自研闭环：d:\\quant_learning\\backtest\\01~20 编号脚本（backtest_lib.py 回测模块、factor_dsl.py DSL）、research_results/scoreboard_*.csv（计分板）、report/量化多因子研究报告.md（完整研究报告）。",
]:
    bullet(doc, t)

p = para(doc, before=10, after=0)
set_font(p.add_run("说明：本文档所有绩效数字来自各体系结果文件（csv / report.md / HTML 报告 / report_data JSON 交叉核对），均可用文中索引的脚本复现。整理人：陈兆祺，2026-10-12。"), 9, color=GRAY)

doc.save(OUT)
print("saved:", OUT)
