# -*- coding: utf-8 -*-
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


OUT = r"D:\quant_learning\output\pdf\陈兆祺-腾讯金融产品管理与研究实习-简历.pdf"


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
    s["line"] = HRFlowable(
        width="100%",
        thickness=0.7,
        color=colors.HexColor("#1F3864"),
        spaceBefore=0,
        spaceAfter=3,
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
    s["bullet2"] = ParagraphStyle(
        "bullet2",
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
        "求职意向：金融产品管理与研究（日常实习）　|　可实习6个月　|　每周4-5天　|　可尽快到岗",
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
        title="陈兆祺-腾讯金融产品管理与研究实习-简历",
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
            "主修：金融产品定价、公司金融、投资组合与风险管理等核心课程",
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
        Paragraph(
            "主修：运筹学、微观经济学、宏观经济学、管理学、会计学",
            st["sub"],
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
            "主修：数据结构、SQL数据库管理、计算机网络、操作系统原理",
            st["sub"],
        )
    )

    # Internship
    story.extend(section(st, "实习经历"))
    story.append(entry(st, "积米尊尚投资有限公司|量化研究员", "2026.06-2026.08"))
    story.append(
        bullet(
            st,
            "金融产品策略评估：搭建2015-2026沪深300动态股票池及\"数据->因子->回测->风险归因->样本外验证\"研究闭环，自建含交易成本、换手率与最大回撤的回测引擎，形成可迭代的策略评估方法。",
        )
    )
    story.append(
        bullet(
            st,
            "风险建模与归因：构建8因子风格风险模型，通过每日横截面回归拆解组合收益来源，识别风格暴露与波动风险，支持策略优化和风险控制。",
        )
    )
    story.append(
        bullet(
            st,
            "数据驱动迭代：对多因子组合做样本外验证与失效归因，定位风格轮动为失效主因；以30因子为特征、按时间序列切分防泄漏，训练梯度提升树预测截面收益，样本外RankIC较线性基线提升76%。",
        )
    )

    story.append(entry(st, "兴和基金管理有限公司|量化实习生", "2025.11-2026.02"))
    story.append(
        bullet(
            st,
            "产品方案设计与落地：开发内部实时量化盯盘与辅助决策Web平台，整合多源金融数据，设计市场情绪、行情异动监控、交易建议、每日复盘等功能，完成从需求到上线的产品方案落地。",
        )
    )
    story.append(
        bullet(
            st,
            "策略迭代与优化：基于价格行为理论参与信号识别->规则定义->回测验证全流程，针对回撤问题引入波动率过滤、动态止损，形成\"发现问题->归因->优化\"的迭代闭环。",
        )
    )

    story.append(entry(st, "海坤投资|行业研究员", "2025.09-2025.11"))
    story.append(
        bullet(
            st,
            "行业与业务策略研究：完成2.8万字IP产业投资研究报告，拆解漫威、宝可梦、原神等头部IP盈利模型，分析AIGC、NFT带来的价值重估机会，输出机构投资参考。",
        )
    )
    story.append(
        bullet(
            st,
            "数据处理与市场分析：整合多智库与上市公司财报，清洗全球IP市场规模、衍生品营收、游戏出海收入等多维数据，绘制行业趋势与市场结构图表。",
        )
    )
    story.append(
        bullet(
            st,
            "投资框架与风险量化：划分一级市场、二级市场、数字藏品三类参与路径，针对稳健型/成长型投资者设计差异化配置方案，梳理政策、人才、供应链、地缘四类风险规避策略。",
        )
    )

    story.append(entry(st, "诚通企业管理（北京）有限公司|项目优化实习生", "2024.06-2024.12"))
    story.append(
        bullet(
            st,
            "用户研究与分层运营：使用SQL提取并分析细分市场用户行为数据，通过K-means聚类识别三类核心用户，辅助建立客户生命周期分层模型，支撑差异化运营。",
        )
    )
    story.append(
        bullet(
            st,
            "产品优化：结合Python与SQL分析用户数据，参与产品功能优先级排序，推动各生命周期阶段用户需求满足，支持细分市场增长策略落地。",
        )
    )

    story.append(entry(st, "华电郑州机械设计研究院|财务与金融分析实习生", "2023.09-2023.12"))
    story.append(
        bullet(
            st,
            "信用与财务风险评估：清洗5万+条项目财务数据，分析资产负债率、流动比率等偿债能力指标，识别潜在流动性风险。",
        )
    )
    story.append(
        bullet(
            st,
            "风险管理：构建风险评估模型并输出报告，提出3项风险缓解建议并被采纳纳入整体解决方案，支持管理层决策。",
        )
    )

    # Projects
    story.extend(section(st, "项目与竞赛"))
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
            "数据分析/编程：Python、SQL、Pandas/NumPy、机器学习基础、Excel、ArcGIS。",
        )
    )
    story.append(
        bullet(
            st,
            "金融/研究：财务与信用风险分析、多因子模型与回测归因、行业/公司研究、商业建模。",
        )
    )
    story.append(
        bullet(
            st,
            "语言/其他：CFA一级备考中、英语（托福80）；熟练运用AI工具辅助研究与方案产出。",
        )
    )

    doc.build(story)


if __name__ == "__main__":
    build()
    print("done")
