# 01_test_tushare.py

import tushare as ts

ts.set_token("74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a")
pro = ts.pro_api()

df = pro.stock_basic(
    exchange='',
    list_status='L',
    fields='ts_code,symbol,name,industry'
)

print(df.head())

# 02_download_pingan.py

import tushare as ts

ts.set_token("74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a")
pro = ts.pro_api()

df = pro.daily(
    ts_code='000001.SZ',
    start_date='20200101',
    end_date='20250101'
)

print(df.head())