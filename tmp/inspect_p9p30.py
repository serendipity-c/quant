import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from lxml import etree

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'

tree = etree.parse(r"D:/quant_learning/tmp/docx_x/word/document.xml")
root = tree.getroot()
body = root.find(f'{{{W}}}body')
paras = [c for c in body if etree.QName(c).localname == 'p']

def describe(p, idx):
    print(f"########## P{idx} ##########")
    # any txbxContent inside?
    tb = list(p.iter(f'{{{W}}}txbxContent'))
    print(f"  txbxContent count: {len(tb)}")
    for t in tb:
        for pp in t.iter(f'{{{W}}}p'):
            txt = ''.join(x.text or '' for x in pp.iter(f'{{{W}}}t'))
            if txt.strip():
                print(f"    txbx para: {txt!r}")
    # drawing info
    for d in p.iter(f'{{{W}}}drawing'):
        anchor = d.find(f'{{{W}}}wp_anchor') if False else None
        # wp namespace
        WP = 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'
        for tag in ('anchor', 'inline'):
            els = d.findall(f'{{{WP}}}{tag}')
            for e in els:
                ext = e.find(f'{{{WP}}}extent')
                h = ext.get('h') if ext is not None else '?'
                w = ext.get('w') if ext is not None else '?'
                name = ''
                docpr = e.find(f'{{{WP}}}docPr')
                if docpr is not None:
                    name = docpr.get('name', '')
                print(f"  drawing {tag}: name={name!r} size={int(w or 0)/914400:.2f}in x {int(h or 0)/914400:.2f}in")
    # pict (VML fallback)
    V = 'urn:schemas-microsoft-com:vml'
    for pct in p.iter(f'{{{W}}}pict'):
        shapes = pct.findall(f'.//{{{V}}}shape') + pct.findall(f'.//{{{V}}}rect') + pct.findall(f'.//{{{V}}}line')
        print(f"  pict with {len(shapes)} vml shapes")
        for s in shapes[:5]:
            print(f"    shape style={s.get('style','')!r}")

describe(paras[9], 9)
describe(paras[30], 30)

# also print P30 full runs
print("\nP30 runs:")
for r in paras[30].findall(f'{{{W}}}r'):
    ts = ''.join(t.text or '' for t in r.findall(f'{{{W}}}t'))
    print(f"  run {ts!r}")

# check what element of P30 holds the drawing: run-level?
print("\nP30 children tags:", [etree.QName(c).localname for c in paras[30]])
print("P9 children tags:", [etree.QName(c).localname for c in paras[9]])
