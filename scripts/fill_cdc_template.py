# -*- coding: utf-8 -*-
"""把真实简历内容填进 CDC 模板的浮动文本框。

直接操作 word/document.xml：按首行签名定位各内容框，
重建其中的段落（Choice/Fallback 双份同步），文本框位置尺寸不动。
"""
import shutil
import sys
import zipfile

from lxml import etree

sys.stdout.reconfigure(encoding="utf-8")

SRC = r"D:\quant_learning\output\word\CDC简历模板-中文黑白.docx"
OUT = r"D:\quant_learning\output\word\陈兆祺-固定收益自营量化实习-CDC模板.docx"

WNS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = "{%s}" % WNS
NSMAP = {"w": WNS}
FONT = "微软雅黑"


def run_el(text, sz, bold=False):
    r = etree.Element(W + "r", nsmap=NSMAP)
    rPr = etree.SubElement(r, W + "rPr")
    rf = etree.SubElement(rPr, W + "rFonts")
    rf.set(W + "ascii", FONT)
    rf.set(W + "hAnsi", FONT)
    rf.set(W + "eastAsia", FONT)
    if bold:
        etree.SubElement(rPr, W + "b")
    szel = etree.SubElement(rPr, W + "sz")
    szel.set(W + "val", str(sz))
    szcs = etree.SubElement(rPr, W + "szCs")
    szcs.set(W + "val", str(sz))
    t = etree.SubElement(r, W + "t")
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = text
    return r


def p_el(text, sz=18, bold=False, before=0, after=20):
    p = etree.Element(W + "p", nsmap=NSMAP)
    pPr = etree.SubElement(p, W + "pPr")
    sp = etree.SubElement(pPr, W + "spacing")
    sp.set(W + "before", str(before))
    sp.set(W + "after", str(after))
    sp.set(W + "line", "264")
    sp.set(W + "lineRule", "auto")
    p.append(run_el(text, sz, bold))
    return p


# ---------- 各文本框新内容（全部真实） ----------

EDU = [
    ("2026.09 - 2028.06            香港中文大学（深圳）          金融学（金融科技方向）        硕士（全日制）", 19, False, 0, 20),
    ("          在修：量化投资与机器学习、金融产品定价、投资组合与风险管理", 17, False, 0, 30),
    ("2022.09 - 2026.06            东北林业大学                  工程管理                      本科 GPA 85.07/100，专业前5%", 19, False, 0, 20),
    ("2023.09 - 2026.06            东北林业大学                  计算机科学与技术              第二学位", 19, False, 0, 20),
]

INTERN = [
    ("2026.06 - 2026.08            积米尊尚投资有限公司          量化研究员", 19, False, 20, 20),
    ("    • 构建8因子风格风险模型，每日横截面回归拆解组合收益来源，识别风格暴露与波动风险；", 18, False, 0, 15),
    ("    • 搭建\"数据->因子->回测->风险归因->样本外验证\"评测闭环，自建含交易成本、换手率与最大回撤的回测引擎；", 18, False, 0, 15),
    ("    • 为公司量化决策系统设计并交付因子DSL表达式引擎与因子评估流水线（IC/ICIR/样本内外复验），代码合入生产仓库。", 18, False, 0, 15),
    ("2025.11 - 2026.02            兴和基金管理有限公司          量化实习生", 19, False, 20, 20),
    ("    • 独立开发内部实时量化盯盘与辅助决策Web平台，完成市场情绪、行情异动、交易建议、每日复盘等功能从需求到上线；", 18, False, 0, 15),
    ("    • 参与信号识别->规则定义->回测验证全流程，引入波动率过滤与动态止损控制回撤，形成\"归因->优化\"迭代闭环。", 18, False, 0, 15),
    ("2025.09 - 2025.11            海坤投资                      行业研究员", 19, False, 20, 20),
    ("    • 独立完成2.8万字IP产业投资研究报告，拆解头部IP盈利模型与AIGC价值重估机会，输出机构投资参考。", 18, False, 0, 15),
    ("2023.09 - 2023.12            华电郑州机械设计研究院        财务与金融分析实习生", 19, False, 20, 20),
    ("    • 清洗5万+条项目财务数据，构建信用风险评估模型，提出3项风险缓解建议并被采纳。", 18, False, 0, 15),
]

PROJECT = [
    ("2026.06 - 至今               A股因子评测记分板体系         个人研究项目 Python/scikit-learn", 19, False, 20, 20),
    ("    • 复现30个经典因子并搭建统一评测记分板：IC/ICIR/t值/IC胜率/样本外IC/夏普/回撤/换手等11维横向对比，按Alpha/风格/机器学习因子分册输出；", 18, False, 0, 15),
    ("    • walk-forward机器学习因子2020-2026.06样本外IC 0.031、ICIR 0.24（t=9.4、IC胜率58.5%），组合夏普1.16，样本外RankIC较线性基线提升76%。", 18, False, 0, 15),
]

SKILLS = [
    ("专业技能：因子设计与评测（IC/ICIR、样本外检验、绩效归因）、多因子风险模型与风格归因、机器学习选股、财务与信用风险分析；", 18, False, 0, 15),
    ("编程技能：Python（pandas/NumPy/scikit-learn）、SQL、Git、Excel，DSL与评测流水线设计；", 18, False, 0, 15),
    ("AI技能：深度使用Claude Code等AI编程工具辅助研究与开发提效，结合MCP数据源接入研究流程。", 18, False, 0, 15),
]

EVAL = [
    ("• 计算机与金融复合背景（金融学硕士+计算机第二学位），擅长数理分析与逻辑思维，本科GPA 85.07/100专业前5%；", 18, False, 0, 15),
    ("• 拥有量化研究完整闭环经验：独立完成数据、因子、回测、风险归因到样本外验证的全流程，并工程化交付因子DSL与评测流水线；", 18, False, 0, 15),
    ("• 拥有量化研究员、行业研究员实习经验，开发过实时盯盘平台，机器学习因子样本外夏普1.16，务实且重验证；", 18, False, 0, 15),
    ("• 性格踏实沉稳、善于沟通协作；base深圳，可实习6个月、每周4-5天，可尽快到岗。", 18, False, 0, 15),
]


def box_text(tx):
    return "".join(t.text or "" for t in tx.iter(W + "t"))


def rebuild(tx, items):
    for child in list(tx):
        tx.remove(child)
    for text, sz, bold, before, after in items:
        tx.append(p_el(text, sz, bold, before, after))


def main():
    z = zipfile.ZipFile(SRC)
    xml = z.read("word/document.xml")
    root = etree.fromstring(xml)

    n_edu = n_intern = n_proj = n_skill = n_eval = n_label = 0
    for tx in root.iter(W + "txbxContent"):
        full = box_text(tx)
        if not full.strip():
            continue
        if full.startswith("2026.09") and "香港中文大学" in full:
            rebuild(tx, EDU)
            n_edu += 1
        elif full.startswith("2020.05"):
            rebuild(tx, INTERN)
            n_intern += 1
        elif full.startswith("2019.11") or full.startswith("2017.11"):
            rebuild(tx, PROJECT)
            n_proj += 1
        elif full.startswith("专业技能：CFA"):
            rebuild(tx, SKILLS)
            n_skill += 1
        elif full.startswith("• 计算机"):
            rebuild(tx, EVAL)
            n_eval += 1
        elif full.strip() == "社会实践":
            for t in tx.iter(W + "t"):
                if t.text and "社会实践" in t.text:
                    t.text = t.text.replace("社会实践", "项目经历")
                    n_label += 1

    print(f"edu={n_edu} intern={n_intern} proj={n_proj} skill={n_skill} eval={n_eval} label={n_label}")
    assert n_edu and n_intern and n_proj and n_skill and n_eval and n_label, "有文本框未命中，检查签名"

    new_xml = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zo:
        for item in z.namelist():
            data = new_xml if item == "word/document.xml" else z.read(item)
            zo.writestr(item, data)
    print("saved:", OUT)


if __name__ == "__main__":
    main()
