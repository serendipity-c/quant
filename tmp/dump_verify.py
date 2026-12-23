import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from lxml import etree

NS = {
    'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
}
W = NS['w']

tree = etree.parse(r"D:/quant_learning/tmp/docx_v/word/document.xml")
root = tree.getroot()
body = root.find(f'{{{W}}}body')

def para_text(p):
    parts = []
    for t in p.iter(f'{{{W}}}t'):
        parts.append(t.text or '')
    return ''.join(parts)

def para_fmt(p):
    """collect run-level formatting summary"""
    out = []
    for r in p.findall(f'{{{W}}}r'):
        rpr = r.find(f'{{{W}}}rPr')
        bold = sz = u = None
        if rpr is not None:
            b = rpr.find(f'{{{W}}}b')
            bold = b is not None and b.get(f'{{{W}}}val') != '0'
            szel = rpr.find(f'{{{W}}}sz')
            if szel is not None:
                sz = szel.get(f'{{{W}}}val')
            uel = rpr.find(f'{{{W}}}u')
            u = uel is not None and uel.get(f'{{{W}}}val') != 'none'
        txt = ''.join(t.text or '' for t in r.findall(f'{{{W}}}t'))
        if txt or bold or sz:
            out.append((txt, bold, sz, u))
    return out

# walk in document order; mark textboxes
def walk(el, depth=0, in_txbx=False):
    for child in el:
        tag = etree.QName(child).localname
        if tag == 'txbxContent':
            print(f"{'  '*depth}<<TEXTBOX START>>")
            walk(child, depth+1, True)
            print(f"{'  '*depth}<<TEXTBOX END>>")
        elif tag == 'p':
            txt = para_text(child)
            fmt = para_fmt(child)
            marker = 'TX ' if in_txbx else 'BODY'
            print(f"{'  '*depth}[{marker}] {txt!r}")
            for (t, b, s, u) in fmt:
                print(f"{'  '*depth}    run {t!r} b={b} sz={s} u={u}")
        elif tag in ('tbl',):
            print(f"{'  '*depth}<<TABLE>>")
            walk(child, depth+1, in_txbx)
        elif tag == 'tr':
            print(f"{'  '*depth}<<ROW>>")
            walk(child, depth+1, in_txbx)
        elif tag == 'tc':
            walk(child, depth+1, in_txbx)
        else:
            walk(child, depth+1, in_txbx)

walk(body)
