import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
import win32com.client

src = r"D:\quant_learning\output\word\陈兆祺简历-互联网产品.docx"
word = win32com.client.DispatchEx("Word.Application")
word.Visible = False
word.DisplayAlerts = 0
try:
    d = word.Documents.Open(src, ReadOnly=True)
    d.Repaginate()
    print(f"total pages: {d.ComputeStatistics(2)}")
    for i in range(1, d.Paragraphs.Count + 1):
        p = d.Paragraphs(i)
        pg = p.Range.Information(3)  # wdActiveEndAdjustedPageNumber
        txt = p.Range.Text.replace("\r", " ").strip()[:50]
        print(f"para{i:02d} page={pg} | {txt}")
    d.Close(False)
finally:
    word.Quit()
