import pandas as pd

final_df = pd.read_csv(
    "data/hs300_raw.csv"
)


final_df = final_df.sort_values(
    ["stock", "trade_date"]
)

final_df = final_df.reset_index(
    drop=True
)
print(final_df.shape)

print(final_df.head())
final_df["momentum20"] = (
    final_df
    .groupby("stock")["close"]
    .transform(
        lambda x:
        x / x.shift(20) - 1
    )
)
final_df["momentum60"] = (
    final_df
    .groupby("stock")["close"]
    .transform(
        lambda x:
        x / x.shift(60) - 1
    )
)

final_df["momentum120"] = (
    final_df
    .groupby("stock")["close"]
    .transform(
        lambda x:
        x / x.shift(120) - 1
    )
)
final_df["future_return5"] = (
    final_df
    .groupby("stock")["close"]
    .transform(
        lambda x:
        x.shift(-5) / x - 1
    )
)
print(
    final_df[
        [
            "stock",
            "trade_date",
            "momentum20",
            "momentum60",
            "momentum120",
            "future_return5"
        ]
    ].tail(20)
)
from scipy.stats import spearmanr
import pandas as pd


def calc_ic(df, factor_name):

    daily_ic = []

    tmp = df[
        [
            "trade_date",
            factor_name,
            "future_return5"
        ]
    ].dropna()

    for date, group in tmp.groupby("trade_date"):

        if len(group) < 30:
            continue

        ic, _ = spearmanr(
            group[factor_name],
            group["future_return5"]
        )

        daily_ic.append(ic)

    daily_ic = pd.Series(daily_ic)

    mean_ic = daily_ic.mean()

    icir = mean_ic / daily_ic.std()

    return mean_ic, icir

for factor in [
    "momentum20",
    "momentum60",
    "momentum120"
]:

    ic, icir = calc_ic(
        final_df,
        factor
    )

    print(
        factor,
        "IC =", round(ic, 6),
        "ICIR =", round(icir, 6)
    )

    import pandas as pd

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
    final_df,
    "momentum20"
)

save_factor(
    final_df,
    "momentum60"
)

save_factor(
    final_df,
    "momentum120"
)