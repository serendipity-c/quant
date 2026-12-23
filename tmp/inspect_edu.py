import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from lxml import etree

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'

tree = etree.parse(r"D:/quant_learning/tmp/docx_x/word/document.xml")
root = tree.getroot()

# 1) find all paragraphs whose text contains GPA
for i, p in enumerate(root.iter(f'{{{W}}}p')):
    txt = ''.join(t.text or '' for t in p.iter(f'{{{W}}}t'))
    if 'GPA' in txt:
        print(f"=== paragraph #{i} (in_txbx={'txbxContent' in [etree.QName(a).localname for a in p.iterancestors()]}) ===")
        print(f"FULL: {txt!r}")
        for ri, r in enumerate(p.findall(f'{{{W}}}r')):
            ts = [t.text or '' for t in r.findall(f'{{{W}}}t')]
            if ts:
                print(f"  run{ri}: {ts!r}")
        print()

# 2) check for anchored drawings in body paragraphs P9+ (index >= 9 of body children paragraphs)
body = root.find(f'{{{W}}}body')
paras = [c for c in body if etree.QName(c).localname == 'p']
print(f"total body-level paragraphs: {len(paras)}")
for i, p in enumerate(paras):
    if i < 9:
        continue
    has_draw = p.find(f'.//{{{W}}}drawing') is not None or p.find(f'.//{{{W}}}pict') is not None
    if has_draw:
        print(f"P{i} CONTAINS DRAWING/PICT")
print("drawing check done for P9+")

# 3) section header P9 pPr (check for borders)
print("P9 XML:")
print(etree.tostring(paras[9], pretty_print=True).decode()[:2000])
