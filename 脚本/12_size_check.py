# 12_size_check.py

import tushare as ts
import pandas as pd
import numpy as np

# =====================================
# Tushare
# =====================================

TOKEN = "74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a"

ts.set_token(TOKEN)

pro = ts.pro_api()

# =====================================
# 读取本地数据
# =====================================

df = pd.read_csv(
    "data/hs300_raw.csv"
)

# =====================================
# 排序
# =====================================

df = df.sort_values(
    ["stock", "trade_date"]
)

df = df.reset_index(drop=True)

# =====================================
# Daily Return
# =====================================

df["daily_return"] = (
    df.groupby("stock")["close"]
      .pct_change()
)

# =====================================
# Volatility20
# =====================================

df["volatility20"] = (
    df.groupby("stock")["daily_return"]
      .transform(
          lambda x:
          x.rolling(20).std()
      )
)

# =====================================
# 只取最近一个月末截面
# =====================================

latest_date = df["trade_date"].max()

cross_section = (
    df[
        df["trade_date"] == latest_date
    ][
        [
            "stock",
            "volatility20"
        ]
    ]
)

print("截面日期:", latest_date)

print(
    cross_section.head()
)

# =====================================
# 获取市值
# =====================================

mv_df = pro.daily_basic(
    trade_date=str(latest_date),
    fields="ts_code,total_mv"
)

# =====================================
# log(Market Cap)
# =====================================

mv_df["log_mv"] = np.log(
    mv_df["total_mv"]
)

# =====================================
# 合并
# =====================================

merged = cross_section.merge(
    mv_df,
    left_on="stock",
    right_on="ts_code",
    how="inner"
)

# =====================================
# 删除缺失值
# =====================================

merged = merged[
    [
        "stock",
        "volatility20",
        "log_mv"
    ]
].dropna()

print("\n样本数:")
print(len(merged))

# =====================================
# 相关矩阵
# =====================================

corr_matrix = merged[
    [
        "volatility20",
        "log_mv"
    ]
].corr()

print("\n相关矩阵:")
print(corr_matrix)

# =====================================
# 直接查看相关系数
# =====================================

corr = corr_matrix.loc[
    "volatility20",
    "log_mv"
]

print("\nVolatility20 与 Log(MV) 相关系数:")

print(round(corr, 4))