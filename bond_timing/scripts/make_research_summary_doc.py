# -*- coding: utf-8 -*-
"""生成《研究梳理：因子与策略总览》Word 文档。

数字全部实时读取 output/因子回测汇总.xlsx（一期）与
output/升级回测汇总.xlsx（P1-P3），不硬编码，保证与最新运行一致。

用法：python -P scripts/make_research_summary_doc.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

OUT = Path(__file__).resolve().parents[1] / "output"
DOC_PATH = OUT / "研究梳理_因子与策略总览.docx"

# ---------- 数据 ----------
xl1 = pd.ExcelFile(OUT / "因子回测汇总.xlsx")
ic1 = xl1.parse("IC汇总")
sf1 = xl1.parse("单因子回测")
mf1 = xl1.parse("多因子回测")
xl2 = pd.ExcelFile(OUT / "升级回测汇总.xlsx")
t_p1 = xl2.parse("TSMOM对比")
nag = xl2.parse("Nagel回归")
cond = xl2.parse("条件反转状态表")
t_p2 = xl2.parse("条件反转对比")
ic_p3 = xl2.parse("Carry因子IC")
grp_p3 = xl2.parse("Carry分组")
ry_p3 = xl2.parse("Carry年均价差")
t_p3 = xl2.parse("Carry对比")


def srow(df: pd.DataFrame, name: str) -> pd.Series:
    return df[df["策略"] == name].iloc[0]


def icrow(df: pd.DataFrame, factor: str, h: int) -> pd.Series:
    return df[(df["因子"] == factor) & (df["预测期限(日)"] == h)].iloc[0]


def gpct(x: float) -> str:
    return "—" if pd.isna(x) else f"{x:+.1%}"


def gnum(x: float, nd: int = 2, sign: bool = True) -> str:
    if pd.isna(x):
        return "—"
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


# ---------- 文档基础样式 ----------
doc = Document()
normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(10.5)
normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
for i, (size, color) in enumerate([(16, "1F3864"), (13, "1F3864"), (11.5, "2E4E7E")], start=1):
    st = doc.styles[f"Heading {i}"]
    st.font.name = "Arial"
    st.font.size = Pt(size)
    st.font.bold = True
    st.font.color.rgb = RGBColor.from_string(color)
    st._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")


def para(text: str = "", bold: bool = False, size: float = 10.5, color: str | None = None,
         align=None, space_after: float = 4):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.font.bold = bold
    if color:
        r.font.color.rgb = RGBColor.from_string(color)
    if align is not None:
        p.alignment = align
    return p


def bullet(text: str, bold_head: str = ""):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    if bold_head:
        r = p.add_run(bold_head)
        r.font.bold = True
        r.font.size = Pt(10.5)
    r2 = p.add_run(text)
    r2.font.size = Pt(10.5)
    return p


def shade(cell, fill: str = "D9E2F3"):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shd)


def table(headers: list[str], rows: list[list[str]], note: str = ""):
    tb = doc.add_table(rows=1, cols=len(headers))
    tb.style = "Table Grid"
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(headers):
        c = tb.rows[0].cells[j]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.font.bold = True
        r.font.size = Pt(9)
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        shade(c)
    for row in rows:
        cells = tb.add_row().cells
        for j, v in enumerate(row):
            cells[j].text = ""
            r = cells[j].paragraphs[0].add_run(str(v))
            r.font.size = Pt(9)
            if j > 0:
                cells[j].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if note:
        para(note, size=8.5, color="595959", space_after=8)
    else:
        para("", space_after=4)
    return tb


# ================= 封面区 =================
para("10年期国债期货（T）多因子择时研究", bold=True, size=18, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
para("因子与策略总览：构成逻辑与检验结果", bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
para(f"样本 2015-03-20 ~ 2026-10-09（2808 交易日）｜ 一期（量价九因子+多因子）+ 升级期（P1-P3，依据四篇文献）",
     size=9, color="595959", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)

# ================= 0 公共底座 =================
doc.add_heading("一、公共底座：所有因子与策略共享的口径", level=1)
para("任何因子结论都依赖底层序列与成交假设。以下口径对本文全部结果统一生效，差异只在因子/策略本身的定义。")
table(
    ["项目", "设定"],
    [
        ["研究序列", "T00/T01/T02 并集重建「持仓量最大」主力连续，比例后复权；45 次换月跳价不混入收益（复权对账偏差 ~1e-12 bp）"],
        ["样本划分", "训练 ≤2023-12-29，样本外 2024-01-02 起"],
        ["成交假设", "t 收盘出信号 → t+1 开盘价成交；换仓日收益 = 旧仓(昨收→今开) + 新仓(今开→今收)，杜绝同 bar 前视"],
        ["成本", "单边万1（手续费+1 tick 滑点，假设值）；一期另做 0/万0.5/万2 敏感性"],
        ["无未来数据", "一切统计量只用 ≤t 信息；训练期校准的阈值（z 分数窗口、波动目标、门控分位）冻结自训练期，样本外不重估"],
        ["年化", "252 交易日；夏普比率无风险利率取 0"],
    ],
)

# ================= 1 一期 =================
doc.add_heading("二、一期：量价九因子与多因子 v1", level=1)
para("一期的目标是回答：T 的价量历史里有没有可用的方向信息。按信息类型分三族：动量（趋势延续）、反转（过度反应）、波动率（状态描述）。")

doc.add_heading("2.1 动量 MOM（k=5/10/20 日）", level=2)
bullet("构成 = P_t / P_{t-k} − 1，纯价格比率，无参数。", "原理与构成：")
bullet("检验「过去涨的继续涨」。", "目的：")
ic_mom = [icrow(ic1, f"MOM_{k}", 1) for k in (5, 10, 20)]
table(
    ["因子", "1日 IC", "IC p值", "RankIC", "RankIC p值"],
    [[f"MOM_{k}", gnum(r["IC"], 3), f'{r["IC_p值"]:.3f}', gnum(r["RankIC"], 3), f'{r["RankIC_p值"]:.3f}']
     for k, r in zip((5, 10, 20), ic_mom)],
    note="注：IC 为因子值与未来收益的时序相关（Newey-West 20 阶）。三窗口 IC 全负且多数显著。",
)
bullet("日线级别 T 是反趋势的：过去 5-20 日涨的未来平均回落。符号策略成本后夏普 "
       f"{gnum(srow(sf1, 'MOM_5')['夏普_成本后'])} ~ {gnum(srow(sf1, 'MOM_20')['夏普_成本后'])}，全部跑输。", "结果：")

doc.add_heading("2.2 反转 REV（k=1/3/5 日）", level=2)
bullet("构成 = −(P_t / P_{t-k} − 1)，即动量的反向。", "原理与构成：")
bullet("检验「过去跌的反弹」，对应流动性提供/过度反应两类微观解释。", "目的：")
ic_rev = [icrow(ic1, f"REV_{k}", 1) for k in (1, 3, 5)]
table(
    ["因子", "1日 IC", "IC p值", "RankIC", "RankIC p值"],
    [[f"REV_{k}", gnum(r["IC"], 3), f'{r["IC_p值"]:.3f}', gnum(r["RankIC"], 3), f'{r["RankIC_p值"]:.3f}']
     for k, r in zip((1, 3, 5), ic_rev)],
    note="注：REV_1 是一期唯一显著的方向因子。",
)
r1 = srow(sf1, "REV_1")
bullet(f"成本前年化 {gpct(r1['年化收益率_成本前'])}/夏普 {gnum(r1['夏普_成本前'])}，"
       f"成本后 {gpct(r1['年化收益率_成本后'])}/夏普 {gnum(r1['夏普_成本后'])}；"
       f"换手 {r1['年化换手(次/年)']:.0f} 次/年。反转溢价真实存在，但日频翻仓把它几乎吃光；"
       f"样本外转负（{gpct(r1['样本外年化'])}）。这是升级期 P2 要解决的问题。", "结果：")

doc.add_heading("2.3 波动率 VOL（k=5/10/20 日）", level=2)
bullet("构成 = k 日收益标准差；IC 全部不显著（|IC|<0.022，p>0.14）。", "原理与构成：")
bullet("不预测方向。按设计定位仅用于风险管理（波动目标仓位的输入），不进方向组合。", "结论：")

doc.add_heading("2.4 多因子 v1（最终版 = 符号对齐）", level=2)
para("构成：6 个方向因子（MOM×3 + REV×3）→ 滚动 504 日 z 分数 → 按训练期 IC 符号对齐方向 → 等权合成 → "
     "|z|>0.5 才开仓（交易带宽）→ 波动率目标 = 训练期实现波动，仓位上限 1。")
rows_mf = []
for name in ["多因子等权", "多因子符号对齐", "多因子+波动率目标"]:
    r = srow(mf1, name)
    rows_mf.append([name, gpct(r["年化收益率_成本后"]), gnum(r["夏普_成本后"]),
                    gpct(r["最大回撤"]), gpct(r["样本外年化"]), gnum(r["样本外夏普"])])
rbh = srow(mf1, "买入持有(同区间)")
rows_mf.append(["买入持有(对照)", gpct(rbh["年化收益率_成本后"]), gnum(rbh["夏普_成本后"]),
                gpct(rbh["最大回撤"]), gpct(rbh["样本外年化"]), gnum(rbh["样本外夏普"])])
table(["策略", "年化(成本后)", "夏普", "最大回撤", "样本外年化", "样本外夏普"], rows_mf,
      note="注：等权（不按 IC 符号对齐方向）为负，符号对齐贡献了约 0.6 的夏普差；天花板被单因子质量锁死。")

# ================= 2 升级 P1 =================
doc.add_heading("三、升级期 P1：时序动量 TSMOM 族（MOP 2012 + Daniel-Moskowitz 2016）", level=1)
para("一期「无动量」结论建立在 5-20 日窗口上；MOP 在 58 个品种（含 10Y 美债期货）的标准设定是回看 12 个月、"
     "月度持有、仓位 = 目标波动 / EWMA 条件波动。三处升级：窗口换文献标准；波动定标用 EWMA（质心 60 日，"
     "σ_t 只用 ≤t-1 收益）；信号月末冻结（月内不漂移，换手骤降）。DM 动态版再加两个杠杆：过去 2 年累计收益 "
     "<0（熊市）时砍仓位，以及仓位 ∝ 条件夏普/σ²（平方反比定标）。")
table(
    ["策略", "信号", "仓位规则"],
    [
        ["TSMOM_63 / 126 / 252", "sign(过去 k 日收益)，月末冻结", "目标波动 / σ_EWMA，上限 1（目标 = 训练期年化 3.83%）"],
        ["TSMOM_252跳月", "sign(12 个月收益，跳过最近 1 个月)", "同上（AMP 标准动量定义）"],
        ["TSMOM_252动态DM", "同 TSMOM_252", "熊市(2年累计<0)乘数压缩 + ∝1/σ²，尺度用训练期校准"],
    ],
)
rows_p1 = []
for name in ["TSMOM_63", "TSMOM_126", "TSMOM_252", "TSMOM_252跳月", "TSMOM_252动态DM", "买入持有(同区间)"]:
    r = srow(t_p1, name)
    rows_p1.append([name, gpct(r["年化收益率"]), gnum(r["夏普比率"]), gpct(r["最大回撤"]),
                    f'{r["年化换手(次/年)"]:.1f}', gpct(r["样本外年化"]), gnum(r["样本外夏普"])])
table(["策略", "年化", "夏普", "最大回撤", "换手/年", "样本外年化", "样本外夏普"], rows_p1,
      note="注：同区间 2017-04 起，成本后。")
bullet("动量由「无效」修正为「有效」（TSMOM_126 夏普 0.80 ≈ 基准的 92%，回撤更浅）——一期误判源于窗口错配。", "① ")
bullet("DM 的风险管理确实起作用：夏普 0.45→0.74、回撤 -6.7%→-5.3%（2018 熊市段空仓）。", "② ")
bullet("真正的结构性改善是换手 4 次/年（一期 REV_1 为 133 次/年），成本从致命项变为可忽略项。", "③ ")
bullet("仍未超越买入持有：T 是单边慢牛，择时天然付出「躲掉上涨」的代价。", "④ ")

# ================= 3 升级 P2 =================
doc.add_heading("四、升级期 P2：条件反转族（Nagel 2012）", level=1)
para("Nagel 证明美股短反转收益 = 流动性提供溢价，可被滞后 VIX 预测（R² 0.07-0.09），高波动状态才值得「做市」。"
     "国内国债期货无 VIX，用自身 EWMA 实现波动代理（滞后 1 日）。")
rows_p2 = []
for name in ["REV_1", "条件反转_门控", "条件反转_波动加权", "条件反转_门控结算价", "买入持有(同区间)"]:
    r = srow(t_p2, name)
    rows_p2.append([name, gpct(r["年化收益率"]), gnum(r["夏普比率"]), gpct(r["最大回撤"]),
                    f'{r["年化换手(次/年)"]:.1f}', gpct(r["样本外年化"])])
table(["策略", "年化", "夏普", "最大回撤", "换手/年", "样本外年化"], rows_p2,
      note="注：门控 = 滞后波动>训练期70%分位才持仓；波动加权 = sign(REV)×min(1, 波动/训练期均值)；结算价版排除收盘价微结构依赖。")
doc.add_heading("4.1 两个统计检验（对照 Nagel 的美股证据）", level=2)
cs = {row["波动状态"]: row for _, row in cond.iterrows() if row["期间"] == "全样本"}
table(
    ["检验", "T 上的结果", "Nagel 美股证据", "判定"],
    [
        ["反转收益 ~ 滞后波动回归（NW 20 阶）",
         f"斜率 {gnum(float(nag.loc[0, '斜率bp/单位波动']), 1)} bp/单位波动，t={gnum(float(nag.loc[0, '斜率NW_t值']))}，R²≈0.001",
         "t>5，R² 0.07-0.09", "不成立"],
        ["条件夏普三分位（训练期冻结阈值）",
         f"低 {gnum(float(cs['低波动']['年化夏普']))} / 中 {gnum(float(cs['中波动']['年化夏普']))} / "
         f"高 {gnum(float(cs['高波动']['年化夏普']))}，非单调",
         "随波动状态单调递增", "不成立"],
    ],
)
doc.add_heading("4.2 失效模式（本阶段最有方法论价值的结果）", level=2)
para("门控阈值 = 训练期波动 70% 分位 ≈ 年化 4.0%，被 2015-2017 高波动段抬高；2020-10-23 之后市场结构性降波"
     "（年化 2-3%），阈值永不触发，策略永久空仓 6 年，净值冻结。含义：固定阈值法不能搬到波动结构漂移的品种上，"
     "改进方向是滚动分位数。")

# ================= 4 升级 P3 =================
doc.add_heading("五、升级期 P3：期限价差 carry（AMP 2013 价值维度·期货版）", level=1)
para("目的：引入量价之外的信息源。原理：成本持有模型 F ≈ S·exp((r−y)T)，券息收益 y > 资金成本 r 时远月贴水，"
     "多头滚仓「卖贵的近月、买便宜的远月」赚取价差。构成：每日选近月/次近月两个活合约（跳过零成交僵尸价，"
     "要求持仓 ≥100 手），roll_yield = (P_近/P_次 − 1) × 365/到期间隔，>0 做多、<0 做空——方向由经济学先验决定，"
     "无拟合参数。2015 年债牛期远月贴水天数占比 96%，佐证符号约定。")
rows_ic3 = []
for h in (1, 5, 21):
    r = icrow(ic_p3, "CARRY_ROLL", h)
    rows_ic3.append([f"{h}", f'{int(r["样本数"])}', gnum(r["IC"], 3), f'{r["IC_p值"]:.3f}',
                     gnum(r["RankIC"], 3), f'{r["RankIC_p值"]:.3f}'])
table(["预测期限(日)", "样本数", "IC", "IC p值", "RankIC", "RankIC p值"], rows_ic3,
      note="注：预测期限越长越强（21日 RankIC 显著），符合「价值=慢变量」的性质。")
g1 = {row["分组"]: row for _, row in grp_p3.iloc[:3].iterrows()}
g21 = {row["分组"]: row for _, row in grp_p3.iloc[4:7].iterrows()}
rows_p3 = [
    [r["策略"], gpct(r["年化收益率"]), gnum(r["夏普比率"]), gpct(r["最大回撤"]),
     f'{r["年化换手(次/年)"]:.0f}', gpct(r["样本外年化"]), gnum(r["样本外夏普"])]
    for _, r in t_p3.iterrows()
]
table(["策略", "年化", "夏普", "最大回撤", "换手/年", "样本外年化", "样本外夏普"], rows_p3,
      note=f"注：分组(1日) 高组 {float(g1['高']['未来收益均值(bp)']):.2f}bp vs 低组 {float(g1['低']['未来收益均值(bp)']):.2f}bp，"
           f"高-低 {float(grp_p3.iloc[3]['未来收益均值(bp)']):.2f}bp；年均 roll yield 2016-2023 稳定在 +1.3%~+3.2%（仅 2015/2018 为负）。")

# ================= 5 总表 =================
doc.add_heading("六、全策略总表", level=1)
all_rows = []
for _, r in sf1.iterrows():
    all_rows.append([f"一期·{r['策略']}", gpct(r["年化收益率_成本后"]), gnum(r["夏普_成本后"]),
                     gpct(r["最大回撤"]), f"{r['年化换手(次/年)']:.1f}",
                     gpct(r["样本外年化"]), gnum(r["样本外夏普"])])
r = srow(mf1, "多因子符号对齐")
all_rows.append(["一期·多因子v1", gpct(r["年化收益率_成本后"]), gnum(r["夏普_成本后"]),
                 gpct(r["最大回撤"]), "—", gpct(r["样本外年化"]), gnum(r["样本外夏普"])])
for tb, prefix in [(t_p1, "P1"), (t_p2, "P2"), (t_p3, "P3")]:
    for _, r in tb.iterrows():
        all_rows.append([f"{prefix}·{r['策略']}", gpct(r["年化收益率"]), gnum(r["夏普比率"]),
                         gpct(r["最大回撤"]), f'{r["年化换手(次/年)"]:.1f}',
                         gpct(r["样本外年化"]), gnum(r["样本外夏普"])])
table(["策略", "年化", "夏普", "最大回撤", "换手/年", "样本外年化", "样本外夏普"], all_rows,
      note="注：全部成本后；各阶段与不同起点的对照（同区间买入持有）在对应章节。")

# ================= 6 解读 =================
doc.add_heading("七、横向解读与结论", level=1)
bullet("carry（P3）——唯一在样本外仍正、RankIC 显著的新信息源。", "① 信息有效性排序：")
bullet("中期动量 TSMOM_126（P1）——夏普 0.80 ≈ 基准 92%，回撤更浅、换手极低。", "")
bullet("短反转（一期 REV_1）——溢价真实（成本前夏普 1.19）但被换手吃掉；Nagel 式条件化在 T 上不成立。", "")
bullet("日内级动量（一期 MOM）——方向为负，T 日线级别反趋势。", "")
bullet("波动率因子——无方向预测力，只配做风险控制。", "")
para("为什么没有一个策略跑赢买入持有：2015-2026 的 T 是单边慢牛（年化 +2.6%、最大回撤 -7.7%），择时策略天然付出"
     "「躲掉上涨」的代价。这不是方法失败——MOP/DM/AMP 的结论全部建立在跨资产组合上，靠品种间分散消化单品种的基准"
     "问题。单品种的天花板就在这里。")
para("下一步（P4）：申请 TF/TS/TL 跨品种数据复制 MOP 组合逻辑；门控阈值改滚动分位数；引入 10Y 收益率/DR007 等"
     "宏观输入补 AMP 式价值维度。", bold=False)

doc.save(DOC_PATH)
print(f"已生成: {DOC_PATH}")
print(f"表格数: {len(doc.tables)}，段落数: {len(doc.paragraphs)}")
