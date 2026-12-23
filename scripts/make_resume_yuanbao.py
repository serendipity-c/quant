# -*- coding: utf-8 -*-
"""腾讯元宝-AI产品实习生（AIGC/Agent方向）定制简历。

投递时按 HR 要求重命名：姓名-学校-毕业年份-简历id-电话
即：陈兆祺-香港中文大学（深圳）-2028-<腾讯招聘简历ID>-15136196350
（简历ID 需在 careers.tencent.com 建立简历后获得）
"""
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    HRFlowable,
)


OUT = r"D:\quant_learning\output\pdf\陈兆祺-香港中文大学深圳-2028-15136196350-元宝AI产品实习.pdf"


def register_fonts():
    pdfmetrics.registerFont(TTFont("Deng", r"C:\Windows\Fonts\Deng.ttf"))
    pdfmetrics.registerFont(TTFont("DengBold", r"C:\Windows\Fonts\Dengb.ttf"))


def styles():
    s = {}
    s["name"] = ParagraphStyle(
        "name",
        fontName="DengBold",
        fontSize=21,
        leading=25,
        textColor=colors.HexColor("#1F3864"),
        spaceAfter=1,
    )
    s["target"] = ParagraphStyle(
        "target",
        fontName="DengBold",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#2E2E2E"),
        spaceAfter=2,
    )
    s["contact"] = ParagraphStyle(
        "contact",
        fontName="Deng",
        fontSize=8.8,
        leading=12,
        textColor=colors.HexColor("#595959"),
        spaceAfter=1,
    )
    s["section"] = ParagraphStyle(
        "section",
        fontName="DengBold",
        fontSize=10.5,
        leading=13,
        textColor=colors.HexColor("#1F3864"),
        spaceBefore=7,
        spaceAfter=2,
    )
    s["entry"] = ParagraphStyle(
        "entry",
        fontName="Deng",
        fontSize=9.2,
        leading=12,
        textColor=colors.HexColor("#111111"),
        spaceBefore=2,
        spaceAfter=1,
    )
    s["sub"] = ParagraphStyle(
        "sub",
        fontName="Deng",
        fontSize=8.7,
        leading=11,
        textColor=colors.HexColor("#333333"),
        spaceAfter=1,
    )
    s["bullet"] = ParagraphStyle(
        "bullet",
        fontName="Deng",
        bulletFontName="Deng",
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#222222"),
        leftIndent=11,
        firstLineIndent=0,
        bulletIndent=1,
        spaceBefore=0,
        spaceAfter=1,
    )
    return s


def header_flowables(st):
    name = Paragraph("陈兆祺", st["name"])
    target = Paragraph(
        "求职意向：AI产品实习生（AIGC / Agent方向）　|　2028届　|　base深圳　|　可实习6个月　|　每周4-5天　|　可尽快到岗",
        st["target"],
    )
    contact = Paragraph(
        "电话：15136196350　|　邮箱：2283161526@qq.com　|　学校：香港中文大学（深圳）　|　现居深圳",
        st["contact"],
    )
    return [name, target, contact, Spacer(1, 3)]


def section(st, title):
    return [
        Paragraph(title, st["section"]),
        HRFlowable(
            width="100%",
            thickness=0.7,
            color=colors.HexColor("#1F3864"),
            spaceBefore=0,
            spaceAfter=3,
        ),
    ]


def bullet(st, text):
    return Paragraph(text, st["bullet"], bulletText="-")


def entry(st, title, date):
    return Paragraph(
        f'<font name="DengBold">{title}</font>　<font color="#595959">{date}</font>',
        st["entry"],
    )


def build():
    register_fonts()
    st = styles()

    doc = BaseDocTemplate(
        OUT,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=11 * mm,
        bottomMargin=10 * mm,
        title="陈兆祺-AI产品实习生（AIGC/Agent方向）-简历",
        author="陈兆祺",
    )
    frame = Frame(
        doc.leftMargin,
        doc.bottomMargin,
        doc.width,
        doc.height,
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    doc.addPageTemplates([PageTemplate(id="main", frames=[frame])])

    story = []
    story.extend(header_flowables(st))

    # Education
    story.extend(section(st, "教育经历"))
    story.append(
        entry(
            st,
            "香港中文大学（深圳）|金融学硕士（研一）",
            "2026.09-2028.06",
        )
    )
    story.append(
        Paragraph(
            "在修：金融科技（FinTech）、量化投资与机器学习、金融产品定价、公司金融、投资组合与风险管理",
            st["sub"],
        )
    )
    story.append(
        entry(
            st,
            "东北林业大学 奥林学院|工程管理（本科）|GPA 85.07/100，专业前5%",
            "2022.09-2026.06",
        )
    )
    story.append(
        entry(
            st,
            "东北林业大学 计算机工程学院|计算机科学与技术（第二学位）",
            "2023.09-2026.06",
        )
    )
    story.append(
        Paragraph(
            "主修：机器学习与人工智能、数据分析与可视化、概率论与数理统计、数据结构、SQL数据库管理、计算机网络、操作系统原理",
            st["sub"],
        )
    )

    # Internship
    story.extend(section(st, "实习经历"))
    story.append(entry(st, "积米尊尚投资有限公司|量化研究员", "2026.06-2026.08"))
    story.append(
        bullet(
            st,
            "多Agent量化决策系统-DSL与评测模块：实习团队建设含13个分析师Agent与Skill编排的量化决策系统，本人独立负责并交付其中的因子DSL表达式引擎与因子评估流水线（IC/ICIR/样本内外复验），完成研究因子注册与三处同步，代码合入公司生产仓库，把研究员领域方法论沉淀为可执行、可评测、可复用的规范化资产。",
        )
    )
    story.append(
        bullet(
            st,
            "策略评测闭环：搭建2015-2026沪深300动态股票池及\"数据->因子->回测->风险归因->样本外验证\"评测闭环，自建含交易成本、换手率与最大回撤的回测引擎，形成可迭代的评估方法。",
        )
    )
    story.append(
        bullet(
            st,
            "数据驱动迭代与失效归因：以30因子为特征、按时间序列切分防泄漏，训练梯度提升树预测截面收益，样本外RankIC较线性基线提升76%；对组合做样本外验证与失效归因，定位风格轮动为失效主因。",
        )
    )

    story.append(entry(st, "兴和基金管理有限公司|量化实习生", "2025.11-2026.02"))
    story.append(
        bullet(
            st,
            "AI辅助决策产品从0到1：独立完成内部实时量化盯盘与辅助决策Web平台，整合多源金融数据，设计市场情绪、行情异动监控、交易建议、每日复盘等核心功能，完成从需求分析、功能设计到上线的全流程落地。",
        )
    )
    story.append(
        bullet(
            st,
            "产品迭代闭环：基于价格行为理论参与信号识别->规则定义->回测验证全流程，针对回撤问题引入波动率过滤、动态止损，形成\"发现问题->归因->优化\"的迭代闭环。",
        )
    )

    story.append(entry(st, "海坤投资|行业研究员", "2025.09-2025.11"))
    story.append(
        bullet(
            st,
            "AIGC产业研究：独立完成2.8万字IP产业投资研究报告，重点拆解AIGC对内容产业价值链的重塑与头部IP（漫威、宝可梦、原神）盈利模型的影响，输出AIGC驱动的价值重估逻辑与机构投资参考。",
        )
    )
    story.append(
        bullet(
            st,
            "数据处理与投资框架：整合多智库与上市公司财报，清洗全球IP市场规模、衍生品营收等多维数据；针对不同风险偏好投资者设计差异化配置方案。",
        )
    )

    story.append(entry(st, "诚通企业管理（北京）有限公司|项目优化实习生", "2024.06-2024.12"))
    story.append(
        bullet(
            st,
            "用户研究与分层运营：使用SQL提取并分析细分市场用户行为数据，通过K-means聚类识别三类核心用户，辅助建立客户生命周期分层模型，支撑差异化运营。",
        )
    )

    story.append(entry(st, "华电郑州机械设计研究院|财务与金融分析实习生", "2023.09-2023.12"))
    story.append(
        bullet(
            st,
            "信用与财务风险评估：清洗5万+条项目财务数据，构建风险评估模型并输出报告，提出3项风险缓解建议并被采纳。",
        )
    )

    # Projects
    story.extend(section(st, "项目与竞赛"))
    story.append(
        bullet(
            st,
            "AI Agent研究工作流（个人项目）：以Claude Code等AI编程Agent为日常研究主力工具，将研究流程拆解为可编排的Agent任务（数据获取->因子计算->批量评测->报告生成），搭建30+因子自动化评测记分板，横向对比IC/ICIR/换手/回撤等指标，沉淀可复用的Agent协作研究范式。",
        )
    )
    story.append(
        bullet(
            st,
            "全国大学生商业精英挑战赛品牌策划大赛|全国一等奖（2024.12-2025.06）：负责品牌外部环境分析与目标用户定位，支持团队制定针对性品牌策略。",
        )
    )
    story.append(
        bullet(
            st,
            "美国大学生数学建模竞赛|H奖（2025.01-2025.05）：构建指标体系与预测模型，完成数据清洗、特征工程，模型预测准确率85%。",
        )
    )
    story.append(
        bullet(
            st,
            "商业大数据分析工作室|副组长：爬取清洗1万+淘宝物流评价，SnowNLP情感评分识别配送时效与服务痛点，提出用户自主选择快递方案。",
        )
    )

    # Skills
    story.extend(section(st, "专业技能"))
    story.append(
        bullet(
            st,
            "AI工具/Agent：Claude Code等AI编程Agent深度使用（Prompt设计、任务拆解与编排、多Agent协作研究流）；关注元宝/豆包等AI助手产品的专家Agent模式与Skill生态。",
        )
    )
    story.append(
        bullet(
            st,
            "数据/编程：Python、SQL、Pandas/NumPy、机器学习（课程+实习实战）、DSL与评测流水线设计、Excel。",
        )
    )
    story.append(
        bullet(
            st,
            "语言/其他：CFA一级备考中、英语（托福80）；金融产品研究与商业分析背景，可快速理解AI产品的业务场景与用户需求。",
        )
    )

    doc.build(story)


if __name__ == "__main__":
    build()
    print("done")
