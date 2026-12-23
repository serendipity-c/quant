
import pandas as pd
import numpy as np
import tushare as ts
from scipy.stats import spearmanr
from sklearn.linear_model import LinearRegression
df = pd.read_csv("data/hs300_raw.csv")
# ==================================
# tushare
# ==================================

TOKEN = "74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a"

ts.set_token(TOKEN)

pro = ts.pro_api()

# ==================================
# 读取本地数据
# ==================================

df = pd.read_csv(
    "data/hs300_raw.csv"
)

# ==================================
# 排序
# ==================================

df = df.sort_values(
    ["stock", "trade_date"]
)

df = df.reset_index(
    drop=True
)

# ==================================
# Volatility20
# ==================================

df["daily_return"] = (
    df.groupby("stock")["close"]
      .pct_change()
)

df["volatility20"] = (
    df.groupby("stock")["daily_return"]
      .transform(
          lambda x:
          x.rolling(20).std()
      )
)

# ==================================
# FutureReturn60
# ==================================

df["future_return60"] = (
    df.groupby("stock")["close"]
      .transform(
          lambda x:
          x.shift(-60) / x - 1
      )
)

# ==================================
# 月末截面
# ==================================

df["month"] = (
    df["trade_date"]
      .astype(str)
      .str[:6]
)

monthly_df = (
    df.groupby(
        ["stock", "month"]
    )
    .tail(1)
)

# ==================================
# 获取市值
# ==================================

latest_date = str(
    monthly_df["trade_date"].max()
)

mv = pro.daily_basic(
    trade_date=latest_date,
    fields="ts_code,total_mv"
)

mv["log_mv"] = np.log(
    mv["total_mv"]
)

# ==================================
# 合并市值
# ==================================

monthly_df = monthly_df.merge(
    mv[
        [
            "ts_code",
            "log_mv"
        ]
    ],
    left_on="stock",
    right_on="ts_code",
    how="left"
)

# ==================================
# 市值中性化
# ==================================

neutral_list = []

for date, group in monthly_df.groupby(
    "trade_date"
):

    tmp = group.copy()

    tmp = tmp.dropna(
        subset=[
            "volatility20",
            "log_mv"
        ]
    )

    if len(tmp) < 30:
        continue

    X = tmp[["log_mv"]]

    y = tmp["volatility20"]

    model = LinearRegression()

    model.fit(X, y)

    tmp["vol_neutral"] = (
        y
        -
        model.predict(X)
    )

    neutral_list.append(tmp)

neutral_df = pd.concat(
    neutral_list,
    ignore_index=True
)

# ==================================
# Monthly IC
# ==================================

ic_list = []

test_df = neutral_df[
    [
        "trade_date",
        "vol_neutral",
        "future_return60"
    ]
].dropna()

for date, group in test_df.groupby(
    "trade_date"
):

    if len(group) < 30:
        continue

    ic, _ = spearmanr(
        group["vol_neutral"],
        group["future_return60"]
    )

    ic_list.append(ic)

ic_series = pd.Series(ic_list)

mean_ic = ic_series.mean()

ic_std = ic_series.std()

icir = mean_ic / ic_std

print("\n===================")
print("Size Neutralized")
print("===================")

print("Mean IC =", mean_ic)

print("IC Std  =", ic_std)

print("ICIR    =", icir)







# ==================================
# 获取行业
# ==================================

industry_df = pro.stock_basic(
    exchange='',
    list_status='L',
    fields='ts_code,industry'
)

# ==================================
# 合并行业
# ==================================

monthly_df = monthly_df.merge(
    industry_df[
        [
            "ts_code",
            "industry"
        ]
    ],
    left_on="stock",
    right_on="ts_code",
    how="left"
)

# ==================================
# Industry Neutralization
# ==================================

monthly_df["vol_ind_neutral"] = (
    monthly_df["volatility20"]
    -
    monthly_df.groupby(
        [
            "trade_date",
            "industry"
        ]
    )["volatility20"]
    .transform("mean")
)

#行业中性化ic计算

industry_test_df = monthly_df[
    [
        "trade_date",
        "vol_ind_neutral",
        "future_return60"
    ]
].dropna()

ind_ic_list = []

for date, group in industry_test_df.groupby(
    "trade_date"
):

    if len(group) < 30:
        continue

    ic, _ = spearmanr(
        group["vol_ind_neutral"],
        group["future_return60"]
    )

    ind_ic_list.append(ic)

ind_ic_series = pd.Series(ind_ic_list)

ind_mean_ic = ind_ic_series.mean()

ind_ic_std = ind_ic_series.std()

ind_icir = ind_mean_ic / ind_ic_std

print("\n===================")
print("Industry Neutralized")
print("===================")

print("Mean IC =", ind_mean_ic)

print("IC Std  =", ind_ic_std)

print("ICIR    =", ind_icir)


# ==================================
# Industry + Size Neutralization
# ==================================

double_neutral_list = []

for date, group in monthly_df.groupby("trade_date"):

    tmp = group.copy()

    tmp = tmp.dropna(
        subset=[
            "volatility20",
            "log_mv",
            "industry"
        ]
    )

    if len(tmp) < 30:
        continue

    # 行业哑变量(Dummy Variable)
    industry_dummy = pd.get_dummies(
        tmp["industry"],
        drop_first=True
    )

    # 拼接特征矩阵
    X = pd.concat(
        [
            tmp[["log_mv"]],
            industry_dummy
        ],
        axis=1
    )

    y = tmp["volatility20"]

    model = LinearRegression()

    model.fit(X, y)

    tmp["vol_double_neutral"] = (
        y
        -
        model.predict(X)
    )

    double_neutral_list.append(tmp)

double_neutral_df = pd.concat(
    double_neutral_list,
    ignore_index=True
)


double_test_df = double_neutral_df[
    [
        "trade_date",
        "vol_double_neutral",
        "future_return60"
    ]
].dropna()
double_ic_list = []

for date, group in double_test_df.groupby(
    "trade_date"
):

    if len(group) < 30:
        continue

    ic, _ = spearmanr(
        group["vol_double_neutral"],
        group["future_return60"]
    )

    double_ic_list.append(ic)

double_ic_series = pd.Series(
    double_ic_list
)

double_mean_ic = (
    double_ic_series.mean()
)

double_ic_std = (
    double_ic_series.std()
)

double_icir = (
    double_mean_ic
    /
    double_ic_std
)

print("\n===================")
print("Industry + Size Neutralized")
print("===================")

print("Mean IC =", double_mean_ic)

print("IC Std  =", double_ic_std)

print("ICIR    =", double_icir)
