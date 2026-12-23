# -*- coding: utf-8 -*-
"""收尾：1) 删除末尾空段落(页底装饰线锚点, 原本就渲染在页外) 2) 兴和实习bullet去掉与项目经历重复的数据"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
import docx
from docx.oxml.ns import qn

PATH = r"D:\quant_learning\output\word\陈兆祺简历-互联网产品.docx"
doc = docx.Document(PATH)
paras = doc.paragraphs

# 1) 兴和 岗位职责 bullet：去掉重复的 60余名/2000+ 数据（保留在项目经历里）
for p in paras:
    if p.text.startswith('• 岗位职责：从 0 到 1 主导设计内部 AI 智能盯盘产品'):
        for r in p.runs:
            if r.text.startswith('：从 0 到 1 主导设计'):
                r.text = ('：从 0 到 1 主导设计内部 AI 智能盯盘产品「智盯盘」并推动上线试运行，'
                          '完成痛点调研、功能架构设计、Web 开发到迭代的全流程（详见项目经历）。')
        print("兴和 bullet 已更新:", p.text[:60], "...")
        break

# 2) 删除最后一个空段落（含页外装饰线锚点）
last = paras[-1]
assert last.text == '', f"last para not empty: {last.text!r}"
last._p.getparent().remove(last._p)
print("末尾空段落已删除")

doc.save(PATH)

paras2 = doc.paragraphs
print(f"now {len(paras2)} paragraphs; last = {paras2[-1].text[:50]!r}")
