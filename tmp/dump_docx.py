import sys, io
import docx

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

path = r"D:\quant_learning\output\word\陈兆祺简历-互联网产品.docx"
d = docx.Document(path)

def fmt_run(r):
    size = r.font.size.pt if r.font.size else None
    color = r.font.color.rgb if (r.font.color and r.font.color.rgb) else None
    return f"text={r.text!r} bold={r.bold} size={size} color={color} font={r.font.name}"

# paragraphs in document body order (including those inside tables is separate)
print("======== BODY PARAGRAPHS ========")
for i, p in enumerate(d.paragraphs):
    print(f"[P{i}] style={p.style.name!r} align={p.alignment} text={p.text!r}")
    for r in p.runs:
        print(f"      run: {fmt_run(r)}")

print("======== TABLES ========")
for ti, t in enumerate(d.tables):
    print(f"=== TABLE {ti}: {len(t.rows)} rows x {len(t.columns)} cols ===")
    for ri, row in enumerate(t.rows):
        for ci, cell in enumerate(row.cells):
            for pi, p in enumerate(cell.paragraphs):
                print(f"  [T{ti} R{ri}C{ci}P{pi}] style={p.style.name!r} text={p.text!r}")
                for r in p.runs:
                    print(f"        run: {fmt_run(r)}")

# sections / page setup
for si, s in enumerate(d.sections):
    print(f"SECTION {si}: page={s.page_width}x{s.page_height} margins L{s.left_margin} R{s.right_margin} T{s.top_margin} B{s.bottom_margin}")

# styles overview
print("======== STYLES USED ========")
used = set(p.style.name for p in d.paragraphs)
for s in d.styles:
    try:
        if s.name in used:
            f = s.font
            print(f"style {s.name!r}: size={f.size.pt if f.size else None} bold={f.bold} font={f.name}")
    except Exception:
        pass
