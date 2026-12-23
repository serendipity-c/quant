import tushare as ts

ts.set_token("74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a")

pro = ts.pro_api()

df = pro.index_weight(
    index_code='000300.SH',
    start_date='20241201',
    end_date='20241231'
)

print(df.head())

print(df.shape)