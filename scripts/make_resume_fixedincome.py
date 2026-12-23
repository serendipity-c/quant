# -*- coding: utf-8 -*-
"""固定收益/自营量化方向定制简历 v2 - Word版。

参考写法：动词开头+冒号展开+分号递进+加粗结果；自定义「量化研究项目」主分区置于实习前；
技能区改为「研究能力与工具」（技术+用途成对）。所有数字均出自本人 research_results 记分板。
"""
import os
import re

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


OUT = r"D:\quant_learning\output\word\陈兆祺-固定收益自营量化实习-简历.docx"

DARK = RGBColor(0x1F, 0x38, 0x64)
GRAY = RGBColor(0x59, 0x59, 0x59)
TEXT = RGBColor(0x11, 0x11, 0x11)


def set_font(run, size, bold=False, color=TEXT):
    run.font.name = "等线"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "等线")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return run


def para(doc, before=0, after=1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    return p


def bottom_border(p, color="1F3864", sz="6"):
    from docx.oxml import OxmlElement

    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), sz)
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), color)
    pBdr.append(bottom)
    pPr.append(pBdr)


def section(doc, title):
    p = para(doc, before=8, after=3)
    set_font(p.add_run(title), 10.5, bold=True, color=DARK)
    bottom_border(p)


def entry(doc, title, date):
    p = para(doc, before=3, after=1)
    set_font(p.add_run(title), 9.2, bold=True, color=TEXT)
    set_font(p.add_run(f"　{date}"), 9.2, bold=False, color=GRAY)
    return p


def bullet(doc, text):
    """支持 **加粗** 语法的条目，用于突出关键数字与工具。"""
    p = para(doc, after=1.5)
    p.paragraph_format.left_indent = Pt(11)
    p.paragraph_format.first_line_indent = Pt(-11)
    parts = re.split(r"\*\*(.+?)\*\*", text)
    first = True
    for i, part in enumerate(parts):
        if not part:
            continue
        prefix = "- " if first else ""
        set_font(p.add_run(prefix + part), 9, bold=(i % 2 == 1))
        first = False
    return p


def build():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc = Document()

    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.top_margin, sec.bottom_margin = Cm(1.1), Cm(1.0)
    sec.left_margin, sec.right_margin = Cm(1.5), Cm(1.5)
    normal = doc.styles["Normal"]
    normal.font.name = "等线"
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "等线")
    normal.font.size = Pt(9)

    # 页眉信息
    p = para(doc, after=1)
    set_font(p.add_run("陈兆祺"), 21, bold=True, color=DARK)
    p = para(doc, after=2)
    set_font(
        p.add_run("求职方向：量化策略研究（固定收益 / 自营方向）"),
        11,
        bold=True,
        color=RGBColor(0x2E, 0x2E, 0x2E),
    )
    p = para(doc, after=3)
    set_font(
        p.add_run(
            "电话：15136196350　|　邮箱：2283161526@qq.com　|　香港中文大学（深圳）金融学硕士（研一）　|　现居深圳　|　可实习6个月、每周4-5天、可尽快到岗"
        ),
        8.8,
        color=GRAY,
    )

    # 教育经历
    section(doc, "教育经历")
    entry(doc, "香港中文大学（深圳）|金融学硕士（研一）", "2026.09-2028.06")
    p = para(doc, after=1)
    set_font(p.add_run("在修：量化投资与机器学习、金融产品定价、公司金融、投资组合与风险管理"), 8.7)
    entry(doc, "东北林业大学 奥林学院|工程管理（本科）|GPA 85.07/100，专业前5%", "2022.09-2026.06")
    entry(doc, "东北林业大学 计算机工程学院|计算机科学与技术（第二学位）", "2023.09-2026.06")
    p = para(doc, after=1)
    set_font(p.add_run("主修：机器学习与人工智能、概率论与数理统计、数据分析与可视化、数据结构、SQL数据库管理、计算机网络、操作系统原理"), 8.7)

    # 量化研究项目（主分区，置于实习前）
    section(doc, "量化研究项目")
    entry(doc, "A股因子评测记分板体系（30因子复现与横向评测）｜Python, Pandas, scikit-learn", "2026.06-至今")
    bullet(
        doc,
        "复现**30个经典价量/基本面因子**并搭建统一评测记分板：从IC、ICIR、t值、IC胜率、样本外IC到年化、夏普、最大回撤、年换手、实现β共**11个维度**横向对比，"
        "并按Alpha因子、风格因子（市场β/规模/动量/波动率/流动性/价值/成长）、机器学习因子**分册输出**，支撑因子准入与淘汰决策。",
    )
    bullet(
        doc,
        "落实防泄漏与稳健性检验：全部评测按**时间序列切分样本内外（IS/OOS分列）**，辅以分组收益、月度IC序列、因子衰减与相关性检验；"
        "对组合做样本外失效归因，定位**风格轮动**为主要失效来源。",
    )
    bullet(
        doc,
        "实测结果：代表性因子组合**年化11.9%、夏普0.80**，单因子月度IC序列t值绝对值最高达**9.9**；"
        "walk-forward滚动训练的机器学习因子在**2020–2026.06样本外IC 0.031、ICIR 0.24**（t=9.4、IC胜率58.5%），组合**夏普1.16**，样本外RankIC较线性基线**提升76%**。",
    )

    # 实习经历
    section(doc, "实习经历")
    entry(doc, "积米尊尚投资有限公司|量化研究员", "2026.06-2026.08")
    bullet(
        doc,
        "构建**8因子风格风险模型**：通过每日横截面回归拆解组合收益来源，识别风格暴露与波动风险，支持策略优化和风险控制。",
    )
    bullet(
        doc,
        "搭建策略评估闭环：建立2015-2026沪深300动态股票池及\"数据->因子->回测->风险归因->样本外验证\"研究流程，"
        "自建含**交易成本、换手率与最大回撤**的回测引擎，形成可迭代的策略评估方法。",
    )
    bullet(
        doc,
        "工程化交付：为公司量化决策系统设计并交付**因子DSL表达式引擎**与因子评估流水线（**IC/ICIR/样本内外复验**），"
        "完成研究因子注册与三处同步，代码合入公司生产仓库。",
    )

    entry(doc, "兴和基金管理有限公司|量化实习生", "2025.11-2026.02")
    bullet(
        doc,
        "独立开发内部**实时量化盯盘与辅助决策Web平台**：整合多源金融数据，设计市场情绪、行情异动监控、交易建议、每日复盘等核心功能，完成从需求到上线全流程。",
    )
    bullet(
        doc,
        "策略迭代与风控：基于价格行为理论参与信号识别->规则定义->回测验证全流程，针对回撤问题引入**波动率过滤、动态止损**，形成\"发现问题->归因->优化\"迭代闭环。",
    )

    entry(doc, "海坤投资|行业研究员", "2025.09-2025.11")
    bullet(
        doc,
        "独立完成**2.8万字**IP产业投资研究报告：拆解漫威、宝可梦、原神等头部IP盈利模型，分析AIGC、NFT带来的价值重估机会，输出机构投资参考。",
    )
    bullet(
        doc,
        "整合多智库与上市公司财报，清洗全球IP市场规模、衍生品营收等多维数据；针对不同风险偏好投资者设计差异化配置方案。",
    )

    entry(doc, "诚通企业管理（北京）有限公司|项目优化实习生", "2024.06-2024.12")
    bullet(
        doc,
        "使用SQL提取并分析细分市场用户行为数据，通过**K-means聚类**识别三类核心用户，辅助建立客户生命周期分层模型，支撑差异化运营。",
    )

    entry(doc, "华电郑州机械设计研究院|财务与金融分析实习生", "2023.09-2023.12")
    bullet(
        doc,
        "清洗**5万+条**项目财务数据，分析资产负债率、流动比率等偿债能力指标，构建信用风险评估模型并输出报告，提出**3项**风险缓解建议并被采纳。",
    )

    # 研究能力与工具
    section(doc, "研究能力与工具")
    bullet(
        doc,
        "量化研究：因子设计与评测（**IC/ICIR、样本外检验、分组收益、绩效归因**）、多因子风险模型与风格归因、机器学习选股（GBDT、walk-forward验证）、财务与信用风险分析。",
    )
    bullet(
        doc,
        "编程与工具：Python（pandas、NumPy、scikit-learn）、SQL、Git、Excel；**DSL与评测流水线设计**。",
    )
    bullet(
        doc,
        "AI提效：深度使用**Claude Code**等AI编程工具辅助研究与开发，结合MCP数据源接入研究流程，显著提升因子研究与代码交付效率。",
    )

    doc.save(OUT)


if __name__ == "__main__":
    build()
    print("done:", OUT)
