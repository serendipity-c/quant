from scipy.stats import spearmanr
import pandas as pd


def calc_ic(
    dataframe,
    factor_name,
    label_name,
    min_stock_num=30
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

        if len(group) < min_stock_num:
            continue

        ic, _ = spearmanr(
            group[factor_name],
            group[label_name]
        )

        daily_ic.append(
            {
                "trade_date": date,
                "ic": ic
            }
        )

    ic_df = pd.DataFrame(daily_ic)

    mean_ic = ic_df["ic"].mean()

    ic_std = ic_df["ic"].std()

    icir = mean_ic / ic_std

    return mean_ic, ic_std, icir, ic_df