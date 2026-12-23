import tushare as ts
import pandas as pd

ts.set_token("74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a")

pro = ts.pro_api()

hs300 = pro.index_weight(
    index_code="000300.SH",
    start_date="20241201",
    end_date="20241231"
)

codes = hs300["con_code"].tolist()

print("股票数量：", len(codes))

print(codes[:10])

codes = hs300["con_code"].tolist()

print("股票数量：", len(codes))

print(codes[:10])
test_codes = codes[:10]

print(test_codes)