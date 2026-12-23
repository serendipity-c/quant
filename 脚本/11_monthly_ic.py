import pandas as pd
from scipy.stats import spearmanr
import tushare as ts

TOKEN = "74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a"

ts.set_token(TOKEN)

pro = ts.pro_api()
# ==========================
# 读取数据
# ==========================

df = pd.read_csv(
    "data/hs300_raw.csv"
)

# ==========================
# 排序
# ==========================

df = df.sort_values(
    ["stock", "trade_date"]
)

df = df.reset_index(
    drop=True
)

# ==========================
# 构造 Volatility20
# ==========================

df["daily_return"] = (
    df.groupby("stock")["close"]
      .pct_change()
)

df["volatility20monthly"] = (
    df.groupby("stock")["daily_return"]
      .transform(
          lambda x:
          x.rolling(20).std()
      )
)

# ==========================
# Future Return 60
# ==========================

df["future_return60"] = (
    df.groupby("stock")["close"]
      .transform(
          lambda x:
          x.shift(-60) / x - 1
      )
)

# ==========================
# 月份字段
# ==========================

df["month"] = (
    df["trade_date"]
    .astype(str)
    .str[:6]
)

# ==========================
# 每只股票取月末
# ==========================

monthly_df = (
    df
    .groupby(["stock", "month"])
    .tail(1)
)

# ==========================
# 去空值
# ==========================

monthly_df = monthly_df[
    [
        "trade_date",
        "volatility20monthly",
        "future_return60"
    ]
].dropna()

print("样本数:", monthly_df.shape)

# ==========================
# Monthly IC
# ==========================

monthly_ic = []

for date, group in monthly_df.groupby("trade_date"):

    if len(group) < 30:
        continue

    ic, _ = spearmanr(
        group["volatility20monthly"],
        group["future_return60"]
    )

    monthly_ic.append(ic)

monthly_ic = pd.Series(monthly_ic)

# ==========================
# 统计结果
# ==========================

mean_ic = monthly_ic.mean()

ic_std = monthly_ic.std()

icir = mean_ic / ic_std

print("\n==========")
print("Monthly IC")
print("==========")

print("Mean IC =", mean_ic)

print("IC Std  =", ic_std)

print("ICIR    =", icir)

import os

os.makedirs(
    "factor_library",
    exist_ok=True
)

save_df = df[
    [
        "stock",
        "trade_date",
        "volatility20monthly"
    ]
]

save_df.to_csv(
    "factor_library/volatility20monthly.csv",
    index=False,
    encoding="utf-8-sig"
)

daily_basic = pro.daily_basic(
    trade_date="20241231",
    fields="ts_code,total_mv"
)

print(daily_basic.head())

import numpy as np

daily_basic["log_mv"] = np.log(
    daily_basic["total_mv"]
)
from sklearn.linear_model import LinearRegression

X = group[["log_mv"]]

y = group["volatility20"]

model = LinearRegression()

model.fit(X, y)

group["vol_residual"] = (
    y
    -
    model.predict(X)
)
from utils.factor_utils import calc_ic
calc_ic(
    df,
    "vol_residual",
    "future_return60"
)
