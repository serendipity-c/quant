import os
import numpy as np
import pandas as pd
from scipy.stats import spearmanr


# ============================================================
# 0. 参数配置
# ============================================================

RAW_DATA_PATH = "data/hs300_raw.csv"

FACTOR_SAVE_PATH = (
    "factor_library/"
    "return_stability_factor.csv"
)

SUMMARY_SAVE_PATH = (
    "research_results/"
    "return_stability_replication_summary.csv"
)

IC_DETAIL_SAVE_PATH = (
    "research_results/"
    "return_stability_ic_detail.csv"
)

LOOKBACK_WINDOW = 20

FORWARD_WINDOWS = [
    1,
    5,
    20,
    60,
]

MIN_STOCK_NUM = 30


# ============================================================
# 1. 创建目录
# ============================================================

os.makedirs(
    "factor_library",
    exist_ok=True,
)

os.makedirs(
    "research_results",
    exist_ok=True,
)


# ============================================================
# 2. 读取本地HS300行情
# ============================================================

df = pd.read_csv(
    RAW_DATA_PATH,
    dtype={
        "stock": str,
        "trade_date": str,
    },
)

required_columns = {
    "stock",
    "trade_date",
    "close",
}

missing_columns = (
    required_columns
    - set(df.columns)
)

if missing_columns:
    raise ValueError(
        "行情数据缺少字段："
        f"{missing_columns}"
    )


# ============================================================
# 3. 清洗数据
# ============================================================

df["stock"] = (
    df["stock"]
    .astype(str)
)

df["trade_date"] = (
    df["trade_date"]
    .astype(str)
    .str.replace(
        ".0",
        "",
        regex=False,
    )
    .str.zfill(8)
)

df["close"] = pd.to_numeric(
    df["close"],
    errors="coerce",
)

df = (
    df.sort_values(
        [
            "stock",
            "trade_date",
        ]
    )
    .drop_duplicates(
        subset=[
            "stock",
            "trade_date",
        ],
        keep="last",
    )
    .reset_index(drop=True)
)

print(
    "原始数据规模：",
    df.shape,
)

print(
    "股票数量：",
    df["stock"].nunique(),
)

print(
    "日期范围：",
    df["trade_date"].min(),
    "至",
    df["trade_date"].max(),
)


# ============================================================
# 4. 构造日收益率
# ============================================================

df["return"] = (
    df.groupby("stock")["close"]
    .pct_change(
        fill_method=None
    )
)


# ============================================================
# 5. 构造 Return Stability Factor
# ============================================================
# 因子库公式：
#
# Return_Stability_Factor
# =
# -TS_STD(return, 20)
#
# 波动率越低，负波动率越高，
# 因子方向统一为：
# 因子值越高，理论预期收益越高。

df["return_stability_factor"] = (
    -df.groupby("stock")["return"]
    .transform(
        lambda series:
        series.rolling(
            window=LOOKBACK_WINDOW,
            min_periods=LOOKBACK_WINDOW,
        ).std()
    )
)


# ============================================================
# 6. 构造多种未来收益标签
# ============================================================

for forward_window in FORWARD_WINDOWS:

    label_name = (
        f"future_return{forward_window}"
    )

    df[label_name] = (
        df.groupby("stock")["close"]
        .transform(
            lambda series,
                   window=forward_window:
            (
                series.shift(-window)
                / series
                - 1
            )
        )
    )


# ============================================================
# 7. 保存因子到因子库
# ============================================================

factor_save_df = (
    df[
        [
            "stock",
            "trade_date",
            "return_stability_factor",
        ]
    ]
    .drop_duplicates(
        subset=[
            "stock",
            "trade_date",
        ],
        keep="last",
    )
    .sort_values(
        [
            "stock",
            "trade_date",
        ]
    )
)

factor_save_df.to_csv(
    FACTOR_SAVE_PATH,
    index=False,
    encoding="utf-8-sig",
)

print(
    "\n因子已保存：",
    FACTOR_SAVE_PATH,
)


# ============================================================
# 8. 通用横截面 Rank IC 函数
# ============================================================

def calculate_cross_sectional_ic(
    dataframe,
    factor_name,
    label_name,
    frequency_name,
    min_stock_num=30,
):
    """
    按trade_date计算横截面Spearman Rank IC。

    返回：
    summary_record
    ic_detail_df
    """

    ic_records = []

    test_df = (
        dataframe[
            [
                "trade_date",
                "stock",
                factor_name,
                label_name,
            ]
        ]
        .dropna()
        .copy()
    )

    for trade_date, group in (
        test_df.groupby("trade_date")
    ):

        if len(group) < min_stock_num:
            continue

        if (
            group[factor_name]
            .nunique()
            < 2
        ):
            continue

        if (
            group[label_name]
            .nunique()
            < 2
        ):
            continue

        ic, p_value = spearmanr(
            group[factor_name],
            group[label_name],
        )

        if pd.isna(ic):
            continue

        ic_records.append(
            {
                "frequency": frequency_name,
                "trade_date": trade_date,
                "factor_name": factor_name,
                "label_name": label_name,
                "stock_count": len(group),
                "ic": ic,
                "p_value": p_value,
            }
        )

    ic_detail_df = pd.DataFrame(
        ic_records
    )

    if ic_detail_df.empty:

        summary_record = {
            "frequency": frequency_name,
            "factor_name": factor_name,
            "label_name": label_name,
            "valid_periods": 0,
            "mean_ic": np.nan,
            "ic_std": np.nan,
            "icir": np.nan,
            "positive_ic_ratio": np.nan,
        }

        return (
            summary_record,
            ic_detail_df,
        )

    mean_ic = (
        ic_detail_df["ic"]
        .mean()
    )

    ic_std = (
        ic_detail_df["ic"]
        .std(ddof=1)
    )

    if (
        pd.isna(ic_std)
        or np.isclose(ic_std, 0)
    ):
        icir = np.nan

    else:
        icir = mean_ic / ic_std

    positive_ic_ratio = (
        ic_detail_df["ic"] > 0
    ).mean()

    summary_record = {
        "frequency": frequency_name,
        "factor_name": factor_name,
        "label_name": label_name,
        "valid_periods": len(ic_detail_df),
        "mean_ic": mean_ic,
        "ic_std": ic_std,
        "icir": icir,
        "positive_ic_ratio": (
            positive_ic_ratio
        ),
    }

    return (
        summary_record,
        ic_detail_df,
    )


# ============================================================
# 9. 创建日频研究数据
# ============================================================

daily_df = df.copy()


# ============================================================
# 10. 创建月末研究数据
# ============================================================

df["month"] = (
    df["trade_date"]
    .str[:6]
)

monthly_df = (
    df.groupby(
        [
            "stock",
            "month",
        ],
        group_keys=False,
    )
    .tail(1)
    .copy()
)

print(
    "\n月末截面规模：",
    monthly_df.shape,
)

print(
    "月末月份数量：",
    monthly_df["month"].nunique(),
)


# ============================================================
# 11. 批量测试日频与月频 IC
# ============================================================

summary_records = []
all_ic_detail = []

factor_name = (
    "return_stability_factor"
)

for forward_window in FORWARD_WINDOWS:

    label_name = (
        f"future_return{forward_window}"
    )

    # ------------------------------
    # 日频IC
    # ------------------------------

    (
        daily_summary,
        daily_ic_detail,
    ) = calculate_cross_sectional_ic(
        dataframe=daily_df,
        factor_name=factor_name,
        label_name=label_name,
        frequency_name="daily",
        min_stock_num=MIN_STOCK_NUM,
    )

    summary_records.append(
        daily_summary
    )

    if not daily_ic_detail.empty:
        all_ic_detail.append(
            daily_ic_detail
        )

    # ------------------------------
    # 月末IC
    # ------------------------------

    (
        monthly_summary,
        monthly_ic_detail,
    ) = calculate_cross_sectional_ic(
        dataframe=monthly_df,
        factor_name=factor_name,
        label_name=label_name,
        frequency_name="month_end",
        min_stock_num=MIN_STOCK_NUM,
    )

    summary_records.append(
        monthly_summary
    )

    if not monthly_ic_detail.empty:
        all_ic_detail.append(
            monthly_ic_detail
        )


# ============================================================
# 12. 汇总结果
# ============================================================

summary_df = pd.DataFrame(
    summary_records
)

summary_df = summary_df[
    [
        "frequency",
        "factor_name",
        "label_name",
        "valid_periods",
        "mean_ic",
        "ic_std",
        "icir",
        "positive_ic_ratio",
    ]
]

summary_df.to_csv(
    SUMMARY_SAVE_PATH,
    index=False,
    encoding="utf-8-sig",
)

if all_ic_detail:

    ic_detail_df = pd.concat(
        all_ic_detail,
        ignore_index=True,
    )

    ic_detail_df.to_csv(
        IC_DETAIL_SAVE_PATH,
        index=False,
        encoding="utf-8-sig",
    )


# ============================================================
# 13. 打印复现矩阵
# ============================================================

print("\n")
print("=" * 110)
print("Return Stability Factor Replication")
print("=" * 110)

print(
    summary_df.to_string(
        index=False,
        formatters={
            "mean_ic": (
                lambda value:
                f"{value:.6f}"
            ),
            "ic_std": (
                lambda value:
                f"{value:.6f}"
            ),
            "icir": (
                lambda value:
                f"{value:.6f}"
            ),
            "positive_ic_ratio": (
                lambda value:
                f"{value:.2%}"
            ),
        },
    )
)

print("=" * 110)


# ============================================================
# 14. 与现有因子库结果比较
# ============================================================

LIBRARY_RANK_IC = 0.041
LIBRARY_RANK_ICIR = 0.1758

summary_df["ic_distance_to_library"] = (
    summary_df["mean_ic"]
    - LIBRARY_RANK_IC
).abs()

summary_df["icir_distance_to_library"] = (
    summary_df["icir"]
    - LIBRARY_RANK_ICIR
).abs()

summary_df["combined_distance"] = (
    summary_df[
        "ic_distance_to_library"
    ]
    +
    summary_df[
        "icir_distance_to_library"
    ]
)

closest_result = (
    summary_df.sort_values(
        "combined_distance"
    )
    .iloc[0]
)

print("\n现有因子库参考值：")

print(
    f"Rank IC   = "
    f"{LIBRARY_RANK_IC:.4f}"
)

print(
    f"Rank ICIR = "
    f"{LIBRARY_RANK_ICIR:.4f}"
)

print("\n当前复现中最接近的口径：")

print(
    "Frequency   ：",
    closest_result["frequency"],
)

print(
    "Label       ：",
    closest_result["label_name"],
)

print(
    "Mean IC     ：",
    f"{closest_result['mean_ic']:.6f}",
)

print(
    "ICIR        ：",
    f"{closest_result['icir']:.6f}",
)


# ============================================================
# 15. 保存含比较距离的结果
# ============================================================

summary_df.to_csv(
    SUMMARY_SAVE_PATH,
    index=False,
    encoding="utf-8-sig",
)

print(
    "\n汇总结果已保存：",
    SUMMARY_SAVE_PATH,
)

print(
    "IC明细已保存：",
    IC_DETAIL_SAVE_PATH,
)

print(
    "\nReturn Stability 因子复现完成。"
)