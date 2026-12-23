import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
import win32com.client, pymupdf, os

pairs = [
    (r"D:\quant_learning\tmp\陈兆祺简历-互联网产品.backup.20260917_184533.docx",
     r"D:\quant_learning\tmp\orig.pdf", "orig"),
    (r"D:\quant_learning\output\word\陈兆祺简历-互联网产品.docx",
     r"D:\quant_learning\tmp\new.pdf", "new"),
]
word = win32com.client.DispatchEx("Word.Application")
word.Visible = False
word.DisplayAlerts = 0
try:
    for src, dst, tag in pairs:
        d = word.Documents.Open(src, ReadOnly=True)
        d.ExportAsFixedFormat(dst, 17)
        pages = d.ComputeStatistics(2)
        d.Close(False)
        print(f"{tag}: {pages} pages -> {dst}")
finally:
    word.Quit()

for _, dst, tag in pairs:
    doc = pymupdf.open(dst)
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=100)
        out = rf"D:\quant_learning\tmp\{tag}_p{i+1}.png"
        pix.save(out)
        print("saved", out)
