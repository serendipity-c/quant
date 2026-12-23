import sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
import win32com.client

src = r"D:\quant_learning\output\word\陈兆祺简历-互联网产品.docx"
dst = r"D:\quant_learning\tmp\陈兆祺简历-互联网产品-预览.pdf"

word = win32com.client.DispatchEx("Word.Application")
word.Visible = False
word.DisplayAlerts = 0
try:
    d = word.Documents.Open(src, ReadOnly=True)
    pages = d.ComputeStatistics(2)   # wdStatisticPages
    d.ExportAsFixedFormat(dst, 17)   # wdExportFormatPDF
    d.Close(False)
    print(f"pages: {pages}")
    print(f"pdf: {dst} ({os.path.getsize(dst)} bytes)")
finally:
    word.Quit()
