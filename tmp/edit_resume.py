# -*- coding: utf-8 -*-
"""按导师反馈改写 陈兆祺简历-互联网产品.docx

修改点：
1. 删除研究生 GPA（刚入学无 GPA，本科 GPA 保留）
2. 项目制重构：项目背景/目标 + 核心动作 + 结果（含数据）
3. 删除海坤投资行研经历
4. 实习经历 / 项目经历 分开成两个板块
5. 兴和「智盯盘」按建议写成项目：项目名称=从0到1主导设计内部AI智能盯盘产品「智盯盘」，
   产品设计(痛点)→项目背景，功能规划→产品设计，产品落地→核心动作，产品迭代→结果
"""
import shutil, sys, io
from copy import deepcopy
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

import docx
from docx.oxml.ns import qn

PATH = r"D:\quant_learning\output\word\陈兆祺简历-互联网产品.docx"
BACKUP = rf"D:\quant_learning\tmp\陈兆祺简历-互联网产品.backup.{datetime.now():%Y%m%d_%H%M%S}.docx"

shutil.copy2(PATH, BACKUP)
print(f"backup -> {BACKUP}")

doc = docx.Document(PATH)
paras = doc.paragraphs
assert len(paras) == 31, f"expect 31 body paragraphs, got {len(paras)}"
P9, P12, P16, P30 = paras[9]._p, paras[12]._p, paras[16]._p, paras[30]._p

# ---------- 1. 删除研究生 GPA（textbox 内 Choice/Fallback 两份都要清） ----------
XML_SPACE = '{http://www.w3.org/XML/1998/namespace}space'
n_fixed = 0
for p in doc.element.body.iter(qn('w:p')):
    txt = ''.join(t.text or '' for t in p.iter(qn('w:t')))
    if txt.startswith('GPA: 3.85/4'):
        runs = p.findall(qn('w:r'))
        # run0: 'GPA: 3.85/4'  run1: '；' -> 清空，后面「主修课程…」保留
        for r in runs[:2]:
            for t in r.findall(qn('w:t')):
                t.text = ''
        n_fixed += 1
print(f"grad GPA removed in {n_fixed} copies")

# ---------- 2. 段落模板工具 ----------
def strip_noise(p_el):
    """去掉克隆段落里的 bookmark / 拼写检查标记，避免重复 id"""
    for tag in ('w:bookmarkStart', 'w:bookmarkEnd', 'w:proofErr'):
        for e in p_el.findall(f'.//{qn(tag)}'):
            e.getparent().remove(e)
    for p in [p_el]:
        if p.get(qn('w14:paraId')):
            del p.attrib[qn('w14:paraId')]
    return p_el

def set_run_text(run_el, text):
    """设置 run 的文本（合并到第一个 w:t，保留/补充 xml:space）"""
    ts = run_el.findall(qn('w:t'))
    if not ts:
        return
    ts[0].text = text
    if text != text.strip():
        ts[0].set(XML_SPACE, 'preserve')
    for t in ts[1:]:
        run_el.remove(t)

def text_runs(p_el):
    return [r for r in p_el.findall(qn('w:r')) if r.findall(qn('w:t'))]

def make_company(main, date_part):
    """公司/项目标题行：加粗主体 + 非加粗日期（模板 P16）"""
    el = strip_noise(deepcopy(P16))
    rs = text_runs(el)
    assert len(rs) == 2
    set_run_text(rs[0], main)          # bold
    set_run_text(rs[1], date_part)     # regular
    return el

def make_bullet(label, body):
    """要点行：'• ' + 标签 + '：内容'（模板 P12，标签非加粗 9pt）"""
    el = strip_noise(deepcopy(P12))
    rs = text_runs(el)
    assert len(rs) == 3
    set_run_text(rs[1], label)
    set_run_text(rs[2], '：' + body)
    return el

def make_section_header(title):
    """板块标题：克隆 P9（含下方横线装饰），改文字"""
    el = strip_noise(deepcopy(P9))
    rs = text_runs(el)
    assert len(rs) == 1
    set_run_text(rs[0], title)
    return el

# ---------- 3. P9 标题改为「实习经历」 ----------
for r in text_runs(P9):
    if ''.join(t.text or '' for t in r.findall(qn('w:t'))) == '实习/项目':
        set_run_text(r, '实习经历')

# ---------- 4. 新正文内容 ----------
new_elems = []

# === 实习经历 ===
new_elems.append(make_company(
    '深圳巨鹿科技有限公司 | AI量化产品设计 & 开发', '  |  2026.05–2026.09'))
new_elems.append(make_bullet(
    '岗位职责',
    '负责 A 股量化研究平台 SystemQuant 的产品设计与开发全流程，完成从用户研究、需求定义、产品机制设计到开发落地、版本迭代的完整产品闭环（详见项目经历）。'))
new_elems.append(make_bullet(
    '需求分级与质量门禁',
    '制定 P0/P1/P2 三级需求池（50 项功能），P0 定义为上线阻断项并配套自动化验收脚本；设计“未登录可浏览、写操作才触发登录”的渐进式使用路径，通过“样例数据”标注主动管理用户预期。'))

new_elems.append(make_company(
    '兴和基金管理有限公司 | AI 量化产品', '  |  2025.11–2026.02'))
new_elems.append(make_bullet(
    '岗位职责',
    '从 0 到 1 主导设计内部 AI 智能盯盘产品「智盯盘」并推动上线：完成痛点调研、功能架构设计、Web 开发与迭代全流程，产品累计 60 余名内部用户、周调用 2000+ 次（详见项目经历）。'))

new_elems.append(make_company(
    '诚通企业管理（北京）有限公司 | 用研实习生', '  |  2024.06–2024.12'))
new_elems.append(make_bullet(
    '用户洞察',
    '基于 SQL 提取并分析细分市场用户行为数据，使用 K-means 聚类识别三类核心用户群体，辅助建立客户生命周期模型。'))
new_elems.append(make_bullet(
    '产品优化',
    '结合用户行为与生命周期阶段分析调整产品功能优先级，形成从数据发现问题到提出产品优化方向的完整闭环。'))

# === 项目经历 ===
new_elems.append(make_section_header('项目经历'))

new_elems.append(make_company(
    'SystemQuant——A 股量化研究平台（0-1） | 深圳巨鹿科技', '  |  2026.05–2026.09'))
new_elems.append(make_bullet(
    '项目背景',
    '以自身量化研究工作流为蓝本绘制用户旅程（数据准备 → 因子研究 → 回测验证 → 决策复盘），提炼“因子构造门槛高、回测环境搭建成本大、研究成果难沉淀”三大核心痛点，确立“研究工具而非交易工具”的产品定位并冻结 MVP 发布范围。'))
new_elems.append(make_bullet(
    '产品设计',
    '主导设计因子表达式 DSL，对标 WorldQuant 等业界因子语法，让用户以 RANK(TS_MEAN(x, 20)) 一行表达式替代编写 Python 代码完成因子定义；通过 AST 语法白名单机制兼顾 Web 输入场景下的易用性与安全性。'))
new_elems.append(make_bullet(
    '产品落地',
    '设计并上线 AI 辅助决策模块，集成 LLM 估值分析、Kelly 仓位测算、联网多源信息检索与截图技术分析，将模型输出组织为结构化、可回溯的研究报告，探索“人机协作研究”的产品形态。'))
new_elems.append(make_bullet(
    '项目成果',
    '产品经过 26 个版本迭代，从 0 到 1 形成可一键部署的 Web 应用并持续迭代。'))

new_elems.append(make_company(
    '从 0 到 1 主导设计内部 AI 智能盯盘产品「智盯盘」 | 兴和基金', '  |  2025.11–2026.02'))
new_elems.append(make_bullet(
    '项目背景',
    '投资人员信息获取分散、市场异动难以及时发现、盘后复盘效率低，缺乏将多源金融数据整合为可直接使用投资信息的一站式工具，据此立项设计「智盯盘」。'))
new_elems.append(make_bullet(
    '产品设计',
    '梳理核心使用场景与产品需求，完成产品功能架构设计；规划市场行情监控、异动识别与推送、市场情绪分析、交易辅助建议、每日复盘五大核心模块。'))
new_elems.append(make_bullet(
    '产品落地',
    '使用 Claude Code 协同完成 Web 产品开发与功能实现，参与数据接入、核心逻辑设计及交互流程搭建，推动产品从需求构思落地为可实际使用的内部产品。'))
new_elems.append(make_bullet(
    '项目成果',
    '产品上线面向内部用户试运行，累计 60 余名内部用户、周调用 2000+ 次，核心内容上线一周后仍保持高活跃；结合使用反馈与量化策略回测结果持续迭代功能与信息呈现。'))

new_elems.append(make_company(
    '杞滋堂枸杞品牌年轻化升级 | 全国大学生商业精英挑战赛·品牌策划大赛 全国一等奖', '  |  项目成员'))
new_elems.append(make_bullet(
    '项目背景与用户研究',
    '针对枸杞行业年轻用户流失与品牌认知弱的问题，开展市场、竞品及问卷调研，提炼“轻养生、熬夜、个性、体验、朋克养生”等核心用户需求，并完成用户分层与画像。'))
new_elems.append(make_bullet(
    '产品规划',
    '基于用户需求将“传统枸杞”转化为年轻化、场景化产品方案，规划饮品、功能食品、休闲零食等产品矩阵，并设计具体产品形态与使用场景。'))
new_elems.append(make_bullet(
    '数字产品设计',
    '规划品牌线上产品平台信息架构及核心功能，包括产品分类/详情、在线购物、会员体系、服务预约及内容社区，打通品牌认知、用户互动与购买转化链路。'))

# ---------- 5. P30 只保留页底装饰线（清掉旧 bullet 文字） ----------
p30_runs = text_runs(P30)
for r in p30_runs[:3]:           # '• ', label, body — 保留最后的空 run(含装饰线)
    for t in r.findall(qn('w:t')):
        t.text = ''

# ---------- 6. 删除 P10–P29，把新内容插到 P9 之后 ----------
for p in paras[10:30]:
    p._p.getparent().remove(p._p)

cur = P9
for el in new_elems:
    cur.addnext(el)
    cur = el

# ---------- 7. 克隆的横线 drawing 换唯一 id ----------
WP = 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'
doc_prs = doc.element.body.findall(f'.//{{{WP}}}docPr')
ids = [int(d.get('id')) for d in doc_prs if d.get('id') and d.get('id').isdigit()]
# 最后一个新插入的 header 是克隆的（含第二条横线），重新编号
header_elems = [p for p in doc.paragraphs if p.text == '项目经历']
if header_elems:
    for d in header_elems[0]._p.findall(f'.//{{{WP}}}docPr'):
        d.set('id', str(max(ids) + 1))
    V = 'urn:schemas-microsoft-com:vml'
    for s in header_elems[0]._p.findall(f'.//{{{V}}}shape'):
        if s.get('id'):
            s.set('id', f'_line_proj_{max(ids)}')
        spid = '{urn:schemas-microsoft-com:office:office}spid'
        if s.get(spid):
            del s.attrib[spid]

doc.save(PATH)
print("saved:", PATH)
print(f"body paragraphs now: {len(doc.paragraphs)}")
