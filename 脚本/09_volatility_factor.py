import pandas as pd

df = pd.read_csv(
    "data/hs300_raw.csv"
)

df = df.sort_values(
    ["stock", "trade_date"]
)

df = df.reset_index(drop=True)

#构造daily_return
df["daily_return"] = (
    df
    .groupby("stock")["close"]
    .pct_change()
)
#构造 Volatility20
df["volatility20"] = (
    df
    .groupby("stock")["daily_return"]
    .transform(
        lambda x:
        x.rolling(20).std()
    )
)

#保存进因子库
import os

os.makedirs(
    "factor_library",
    exist_ok=True
)

save_df = df[
    [
        "stock",
        "trade_date",
        "volatility20"
    ]
]

save_df.to_csv(
    "factor_library/volatility20.csv",
    index=False,
    encoding="utf-8-sig"
)

print("volatility20 保存成功")

df["future_return20"] = (
    df
    .groupby("stock")["close"]
    .transform(
        lambda x:
        x.shift(-20) / x - 1
    )
)

from utils.factor_utils import calc_ic
ic, ic_std, icir, ic_df = calc_ic(
    df,
    "volatility20",
    "future_return20"
)

print("Mean IC =", ic)
print("IC Std  =", ic_std)
print("ICIR    =", icir)
