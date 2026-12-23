import pandas as pd

# 读取数据

df = pd.read_csv(
    "data/hs300_raw.csv"
)

# 排序

df = df.sort_values(
    ["stock", "trade_date"]
)

df = df.reset_index(
    drop=True
)

# 日收益率

df["daily_return"] = (
    df
    .groupby("stock")["close"]
    .pct_change()
)

# Volatility20

df["volatility20"] = (
    df
    .groupby("stock")["daily_return"]
    .transform(
        lambda x:
        x.rolling(20).std()
    )
)

# Future Return 60

df["future_return60"] = (
    df
    .groupby("stock")["close"]
    .transform(
        lambda x:
        x.shift(-60) / x - 1
    )
)

# 保留需要列

factor_df = df[
    [
        "trade_date",
        "stock",
        "volatility20",
        "future_return60"
    ]
].dropna()

# 每天分层

factor_df["group"] = (
    factor_df
    .groupby("trade_date")["volatility20"]
    .transform(
        lambda x:
        pd.qcut(
            x,
            5,
            labels=[
                "Q1",
                "Q2",
                "Q3",
                "Q4",
                "Q5"
            ]
        )
    )
)

# 各组未来收益

group_return = (
    factor_df
    .groupby("group")
    ["future_return60"]
    .mean()
)

print("\n==========")
print("Group Return")
print("==========")

print(group_return)

# Long Short

long_short = (
    group_return["Q1"]
    -
    group_return["Q5"]
)

print("\nLong Short =", long_short)