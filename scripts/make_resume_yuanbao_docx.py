# -*- coding: utf-8 -*-
"""腾讯元宝-AI产品实习生（AIGC/Agent方向）定制简历 - Word版。

投递时按 HR 要求重命名：姓名-学校-毕业年份-简历id-电话
即：陈兆祺-香港中文大学（深圳）-2028-<腾讯招聘简历ID>-15136196350
（简历ID 需在 careers.tencent.com 建立简历后获得）
"""
import os

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


OUT = r"D:\quant_learning\output\word\陈兆祺-香港中文大学深圳-2028-15136196350-元宝AI产品实习.docx"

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


def para(doc, before=0, after=1, line=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    if line:
        p.paragraph_format.line_spacing = line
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
    p = para(doc, after=1.5)
    p.paragraph_format.left_indent = Pt(11)
    p.paragraph_format.first_line_indent = Pt(-11)
    set_font(p.add_run(f"- {text}"), 9)
    return p


def build():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc = Document()

    # 页面与默认样式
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
        p.add_run(
            "求职意向：AI产品实习生（AIGC / Agent方向）　|　2028届　|　base深圳　|　可实习6个月　|　每周4-5天　|　可尽快到岗"
        ),
        10,
        bold=True,
        color=RGBColor(0x2E, 0x2E, 0x2E),
    )
    p = para(doc, after=3)
    set_font(
        p.add_run(
            "电话：15136196350　|　邮箱：2283161526@qq.com　|　学校：香港中文大学（深圳）　|　现居深圳"
        ),
        8.8,
        color=GRAY,
    )

    # 教育经历
    section(doc, "教育经历")
    entry(doc, "香港中文大学（深圳）|金融学硕士（研一）", "2026.09-2028.06")
    p = para(doc, after=1)
    set_font(p.add_run("在修：金融科技（FinTech）、量化投资与机器学习、金融产品定价、公司金融、投资组合与风险管理"), 8.7)
    entry(doc, "东北林业大学 奥林学院|工程管理（本科）|GPA 85.07/100，专业前5%", "2022.09-2026.06")
    entry(doc, "东北林业大学 计算机工程学院|计算机科学与技术（第二学位）", "2023.09-2026.06")
    p = para(doc, after=1)
    set_font(p.add_run("主修：机器学习与人工智能、数据分析与可视化、概率论与数理统计、数据结构、SQL数据库管理、计算机网络、操作系统原理"), 8.7)

    # 实习经历
    section(doc, "实习经历")
    entry(doc, "积米尊尚投资有限公司|量化研究员", "2026.06-2026.08")
    bullet(
        doc,
        "多Agent量化决策系统-DSL与评测模块：实习团队建设含13个分析师Agent与Skill编排的量化决策系统，"
        "本人独立负责并交付其中的因子DSL表达式引擎与因子评估流水线（IC/ICIR/样本内外复验），完成研究因子注册与三处同步，"
        "代码合入公司生产仓库，把研究员领域方法论沉淀为可执行、可评测、可复用的规范化资产。",
    )
    bullet(
        doc,
        "策略评测闭环：搭建2015-2026沪深300动态股票池及\"数据->因子->回测->风险归因->样本外验证\"评测闭环，"
        "自建含交易成本、换手率与最大回撤的回测引擎，形成可迭代的评估方法。",
    )
    bullet(
        doc,
        "数据驱动迭代与失效归因：以30因子为特征、按时间序列切分防泄漏，训练梯度提升树预测截面收益，样本外RankIC较线性基线提升76%；"
        "对组合做样本外验证与失效归因，定位风格轮动为失效主因。",
    )

    entry(doc, "兴和基金管理有限公司|量化实习生", "2025.11-2026.02")
    bullet(
        doc,
        "AI辅助决策产品从0到1：独立完成内部实时量化盯盘与辅助决策Web平台，整合多源金融数据，"
        "设计市场情绪、行情异动监控、交易建议、每日复盘等核心功能，完成从需求分析、功能设计到上线的全流程落地。",
    )
    bullet(
        doc,
        "产品迭代闭环：基于价格行为理论参与信号识别->规则定义->回测验证全流程，针对回撤问题引入波动率过滤、动态止损，"
        "形成\"发现问题->归因->优化\"的迭代闭环。",
    )

    entry(doc, "海坤投资|行业研究员", "2025.09-2025.11")
    bullet(
        doc,
        "AIGC产业研究：独立完成2.8万字IP产业投资研究报告，重点拆解AIGC对内容产业价值链的重塑与头部IP（漫威、宝可梦、原神）盈利模型的影响，"
        "输出AIGC驱动的价值重估逻辑与机构投资参考。",
    )
    bullet(
        doc,
        "数据处理与投资框架：整合多智库与上市公司财报，清洗全球IP市场规模、衍生品营收等多维数据；针对不同风险偏好投资者设计差异化配置方案。",
    )

    entry(doc, "诚通企业管理（北京）有限公司|项目优化实习生", "2024.06-2024.12")
    bullet(
        doc,
        "用户研究与分层运营：使用SQL提取并分析细分市场用户行为数据，通过K-means聚类识别三类核心用户，辅助建立客户生命周期分层模型，支撑差异化运营。",
    )

    entry(doc, "华电郑州机械设计研究院|财务与金融分析实习生", "2023.09-2023.12")
    bullet(
        doc,
        "信用与财务风险评估：清洗5万+条项目财务数据，构建风险评估模型并输出报告，提出3项风险缓解建议并被采纳。",
    )

    # 项目与竞赛
    section(doc, "项目与竞赛")
    bullet(
        doc,
        "AI Agent研究工作流（个人项目）：以Claude Code等AI编程Agent为日常研究主力工具，将研究流程拆解为可编排的Agent任务"
        "（数据获取->因子计算->批量评测->报告生成），搭建30+因子自动化评测记分板，横向对比IC/ICIR/换手/回撤等指标，"
        "沉淀可复用的Agent协作研究范式。",
    )
    bullet(
        doc,
        "全国大学生商业精英挑战赛品牌策划大赛|全国一等奖（2024.12-2025.06）：负责品牌外部环境分析与目标用户定位，支持团队制定针对性品牌策略。",
    )
    bullet(
        doc,
        "美国大学生数学建模竞赛|H奖（2025.01-2025.05）：构建指标体系与预测模型，完成数据清洗、特征工程，模型预测准确率85%。",
    )
    bullet(
        doc,
        "商业大数据分析工作室|副组长：爬取清洗1万+淘宝物流评价，SnowNLP情感评分识别配送时效与服务痛点，提出用户自主选择快递方案。",
    )

    # 专业技能
    section(doc, "专业技能")
    bullet(
        doc,
        "AI工具/Agent：Claude Code等AI编程Agent深度使用（Prompt设计、任务拆解与编排、多Agent协作研究流）；关注元宝/豆包等AI助手产品的专家Agent模式与Skill生态。",
    )
    bullet(
        doc,
        "数据/编程：Python、SQL、Pandas/NumPy、机器学习（课程+实习实战）、DSL与评测流水线设计、Excel。",
    )
    bullet(
        doc,
        "语言/其他：CFA一级备考中、英语（托福80）；金融产品研究与商业分析背景，可快速理解AI产品的业务场景与用户需求。",
    )

    doc.save(OUT)


if __name__ == "__main__":
    build()
    print("done:", OUT)
