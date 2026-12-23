import tushare as ts
import pandas as pd

ts.set_token("74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a")

pro = ts.pro_api()

test_codes = [
    '600519.SH',
    '300750.SZ',
    '601318.SH'
]

all_data = []

for code in test_codes:

    print("下载:", code)

    df = pro.daily(
        ts_code=code,
        start_date='20240101',
        end_date='20241231'
    )

    df["stock"] = code

    all_data.append(df)

final_df = pd.concat(
    all_data,
    ignore_index=True
)

print(final_df.head())

print(final_df.shape)