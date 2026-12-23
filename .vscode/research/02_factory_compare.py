import pandas as pd
from scipy.stats import spearmanr

# =====================================
# 1. 读取本地数据
# =====================================

df = pd.read_csv("data/hs300_raw.csv")

print("原始数据规模:", df.shape)

# =====================================
# 2. 排序
# =====================================

df = df.sort_values(
    ["stock", "trade_date"]
)

df = df.reset_index(drop=True)

# =====================================
# 3. 构造因子
# =====================================

# 20日动量
df["momentum20"] = (
    df.groupby("stock")["close"]
      .transform(
          lambda x: x / x.shift(20) - 1
      )
)

# 60日动量
df["momentum60"] = (
    df.groupby("stock")["close"]
      .transform(
          lambda x: x / x.shift(60) - 1
      )
)

# 120日动量
df["momentum120"] = (
    df.groupby("stock")["close"]
      .transform(
          lambda x: x / x.shift(120) - 1
      )
)

# =====================================
# 4. 构造Label
# =====================================

# 未来20日收益率

df["future_return20"] = (
    df.groupby("stock")["close"]
      .transform(
          lambda x: x.shift(-20) / x - 1
      )
)

# =====================================
# 5. IC函数
# =====================================

def calc_ic(
    dataframe,
    factor_name,
    label_name
):

    tmp = dataframe[
        [
            "trade_date",
            factor_name,
            label_name
        ]
    ].dropna()

    daily_ic = []

    for date, group in tmp.groupby("trade_date"):

        # 至少30只股票
        if len(group) < 30:
            continue

        ic, _ = spearmanr(
            group[factor_name],
            group[label_name]
        )

        daily_ic.append(ic)

    daily_ic = pd.Series(daily_ic)

    mean_ic = daily_ic.mean()

    ic_std = daily_ic.std()

    icir = mean_ic / ic_std

    return mean_ic, icir


# =====================================
# 6. 比较实验
# =====================================

factor_list = [
    "momentum20",
    "momentum60",
    "momentum120"
]

print("\n")
print("=" * 50)
print("Momentum Factor Research")
print("=" * 50)

for factor in factor_list:

    ic, icir = calc_ic(
        df,
        factor,
        "future_return20"
    )

    print(
        f"{factor:<15}"
        f"IC={ic:.6f}    "
        f"ICIR={icir:.6f}"
    )

print("=" * 50)

df["return"] = (
    df
    .groupby("stock")["close"]
    .pct_change()
)

df["volatility20"] = (
    df
    .groupby("stock")["return"]
    .transform(
        lambda x:
        x.rolling(20).std()
    )
)
def save_factor(
    df,
    factor_name
):

    save_df = df[
        [
            "stock",
            "trade_date",
            factor_name
        ]
    ]

    save_df.to_csv(
        f"factor_library/{factor_name}.csv",
        index=False
    )

    print(
        f"{factor_name} 保存成功"
    )

save_factor(
    df,
    "volatility20"
)

