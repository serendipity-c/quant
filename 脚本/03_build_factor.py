import pandas as pd

df = pd.read_csv("pingan.csv")

df = df.sort_values(
    by="trade_date"
)

df = df.reset_index(
    drop=True
)
#20日动量
print(df.head())
print(df.tail())
df["momentum20"] = (
    df["close"]
    /
    df["close"].shift(20)
    - 1
)
#未来收益
df["future_return5"] = (
    df["close"].shift(-5)
    /
    df["close"]
    - 1
)
print(
    df[
        [
            "trade_date",
            "close",
            "momentum20",
            "future_return5"
        ]
    ].tail(15)
)
df["momentum20"] = (
    df["close"] /
    df["close"].shift(20)
    - 1
)

df["future_return5"] = (
    df["close"].shift(-5)
    /
    df["close"]
    - 1
)

print(
    df[
        [
            "trade_date",
            "close",
            "momentum20",
            "future_return5"
        ]
    ].tail(15)
)
research_df = df[
    [
        "trade_date",
        "momentum20",
        "future_return5"
    ]
].dropna()

print(research_df.shape)
print(research_df.head())

from scipy.stats import spearmanr

ic, pvalue = spearmanr(
    research_df["momentum20"],
    research_df["future_return5"]
)

print("IC =", ic)
print("P-value =", pvalue)

research_df["group"] = pd.qcut(
    research_df["momentum20"],
    5,
    labels=["Q1","Q2","Q3","Q4","Q5"]
)

group_return = (
    research_df.groupby("group")
    ["future_return5"]
    .mean()
)

print(group_return)

long_short = (
    group_return["Q1"]
    -
    group_return["Q5"]
)

print(long_short)