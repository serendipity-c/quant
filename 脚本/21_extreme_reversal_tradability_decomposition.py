from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr


# ============================================================
# 0. 参数配置
# ============================================================

BASE_DIR = Path(
    "data/hs300_2015_2024"
)

ALL_DAILY_PATH = (
    BASE_DIR
    / "hs300_daily_all_stocks.csv"
)

MEMBERSHIP_PATH = (
    BASE_DIR
    / "hs300_membership_daily.csv"
)

FACTOR_SAVE_PATH = (
    Path("factor_library")
    / "extreme_return_reversal_tradable_10y.csv"
)

SUMMARY_SAVE_PATH = (
    Path("research_results")
    / "extreme_reversal_tradability_summary.csv"
)

IC_DETAIL_SAVE_PATH = (
    Path("research_results")
    / "extreme_reversal_tradability_ic_detail.csv"
)

GROUP_RETURN_SAVE_PATH = (
    Path("research_results")
    / "extreme_reversal_tradability_group_return.csv"
)

MIN_STOCK_NUM = 30
QUANTILE_NUM = 5

GROUP_LABELS = [
    "Q1",
    "Q2",
    "Q3",
    "Q4",
    "Q5",
]


# ============================================================
# 1. 样本区间
# ============================================================

SAMPLE_PERIODS = {
    "full_2015_2024": (
        "20150101",
        "20241231",
    ),
    "development_2015_2019": (
        "20150101",
        "20191231",
    ),
    "validation_2020_2022": (
        "20200101",
        "20221231",
    ),
    "test_2023_2024": (
        "20230101",
        "20241231",
    ),
}


# ============================================================
# 2. 创建输出目录
# ============================================================

Path("factor_library").mkdir(
    parents=True,
    exist_ok=True,
)

Path("research_results").mkdir(
    parents=True,
    exist_ok=True,
)


# ============================================================
# 3. 通用清洗函数
# ============================================================

def clean_date_series(series):

    return (
        series
        .astype(str)
        .str.replace(
            ".0",
            "",
            regex=False,
        )
        .str.zfill(8)
    )


def safe_numeric(
    dataframe,
    columns,
):

    for column in columns:

        if column in dataframe.columns:

            dataframe[column] = (
                pd.to_numeric(
                    dataframe[column],
                    errors="coerce",
                )
            )

    return dataframe


# ============================================================
# 4. 检查输入文件
# ============================================================

if not ALL_DAILY_PATH.exists():

    raise FileNotFoundError(
        f"找不到历史行情文件："
        f"{ALL_DAILY_PATH}"
    )

if not MEMBERSHIP_PATH.exists():

    raise FileNotFoundError(
        f"找不到动态成员文件："
        f"{MEMBERSHIP_PATH}"
    )


# ============================================================
# 5. 读取历史股票行情
# ============================================================

daily_df = pd.read_csv(
    ALL_DAILY_PATH,
    dtype={
        "stock": str,
        "ts_code": str,
        "trade_date": str,
    },
)

required_daily_columns = {
    "stock",
    "trade_date",
    "open",
    "close",
}

missing_daily_columns = (
    required_daily_columns
    - set(daily_df.columns)
)

if missing_daily_columns:

    raise ValueError(
        "历史行情缺少字段："
        f"{missing_daily_columns}"
    )

daily_df["stock"] = (
    daily_df["stock"]
    .astype(str)
)

daily_df["trade_date"] = (
    clean_date_series(
        daily_df["trade_date"]
    )
)

daily_df = safe_numeric(
    daily_df,
    [
        "open",
        "high",
        "low",
        "close",
        "pre_close",
        "pct_chg",
        "vol",
        "amount",
    ],
)

daily_df = (
    daily_df
    .dropna(
        subset=[
            "stock",
            "trade_date",
            "open",
            "close",
        ]
    )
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
    .reset_index(drop=True)
)

print("=" * 100)
print(
    "Extreme Return Reversal "
    "Tradability Decomposition"
)
print("=" * 100)

print(
    "历史行情规模：",
    daily_df.shape,
)

print(
    "历史股票数量：",
    daily_df["stock"].nunique(),
)

print(
    "行情日期范围：",
    daily_df["trade_date"].min(),
    "至",
    daily_df["trade_date"].max(),
)


# ============================================================
# 6. 读取动态HS300成员表
# ============================================================

membership_df = pd.read_csv(
    MEMBERSHIP_PATH,
    dtype={
        "stock": str,
        "trade_date": str,
        "snapshot_date": str,
    },
)

membership_df["stock"] = (
    membership_df["stock"]
    .astype(str)
)

membership_df["trade_date"] = (
    clean_date_series(
        membership_df["trade_date"]
    )
)

membership_df = (
    membership_df
    .drop_duplicates(
        subset=[
            "stock",
            "trade_date",
        ],
        keep="last",
    )
    .sort_values(
        [
            "trade_date",
            "stock",
        ]
    )
    .reset_index(drop=True)
)

print(
    "\n动态成员表规模：",
    membership_df.shape,
)

print(
    "动态成员日期数量：",
    membership_df[
        "trade_date"
    ].nunique(),
)


# ============================================================
# 7. 在股票完整历史上计算当日收益
# ============================================================

daily_df["return"] = (
    daily_df.groupby(
        "stock"
    )["close"]
    .pct_change(
        fill_method=None
    )
)


# ============================================================
# 8. 在完整历史上构造未来价格
# ============================================================

stock_group = daily_df.groupby(
    "stock"
)

daily_df["next_open"] = (
    stock_group["open"]
    .shift(-1)
)

daily_df["next_close"] = (
    stock_group["close"]
    .shift(-1)
)

daily_df["second_open"] = (
    stock_group["open"]
    .shift(-2)
)


# ============================================================
# 9. 构造收益拆解标签
# ============================================================

# ------------------------------------------------------------
# A. 次日收盘对当日收盘
# ------------------------------------------------------------
# 这是此前的FutureReturn1。
# 因子在t日收盘后才完全形成，
# 因此不能假设按Close(t)成交。

daily_df["next_close_to_close"] = (
    daily_df["next_close"]
    / daily_df["close"]
    - 1
)


# ------------------------------------------------------------
# B. 次日隔夜收益
# ------------------------------------------------------------
# 从t日收盘到t+1日开盘。
#
# 这部分收益在投资者能够于t+1开盘成交前
# 已经发生，因此主要用于收益来源诊断。

daily_df["next_overnight"] = (
    daily_df["next_open"]
    / daily_df["close"]
    - 1
)


# ------------------------------------------------------------
# C. 次日日内收益
# ------------------------------------------------------------
# t+1日开盘买入，t+1日收盘卖出。
#
# 这是本次最重要的近似可交易标签。

daily_df["next_intraday"] = (
    daily_df["next_close"]
    / daily_df["next_open"]
    - 1
)


# ------------------------------------------------------------
# D. 次日开盘到再下一日开盘
# ------------------------------------------------------------
# t+1日开盘买入，t+2日开盘卖出。
#
# 这是更完整的一日可持有收益，
# 包括t+1日内和t+1收盘至t+2开盘的收益。

daily_df["next_open_to_open"] = (
    daily_df["second_open"]
    / daily_df["next_open"]
    - 1
)


# ============================================================
# 10. 检查收益拆解恒等关系
# ============================================================
# 复利意义下：
#
# (1 + close_to_close)
# =
# (1 + overnight)
# ×
# (1 + intraday)

daily_df["decomposition_error"] = (
    (
        1
        + daily_df[
            "next_close_to_close"
        ]
    )
    -
    (
        (
            1
            + daily_df[
                "next_overnight"
            ]
        )
        *
        (
            1
            + daily_df[
                "next_intraday"
            ]
        )
    )
)

decomposition_error = (
    daily_df[
        "decomposition_error"
    ]
    .abs()
    .dropna()
)

print(
    "\n收益拆解最大绝对误差：",
    decomposition_error.max(),
)

print(
    "收益拆解平均绝对误差：",
    decomposition_error.mean(),
)


# ============================================================
# 11. 先计算动态成员当日收益排名
# ============================================================
# 当日横截面排名必须只在当日真实HS300成员中计算。

rank_source_df = membership_df.merge(
    daily_df[
        [
            "stock",
            "trade_date",
            "return",
        ]
    ],
    on=[
        "stock",
        "trade_date",
    ],
    how="inner",
    validate="one_to_one",
)

rank_source_df = (
    rank_source_df
    .dropna(
        subset=[
            "return",
        ]
    )
    .copy()
)

rank_source_df["return_rank"] = (
    rank_source_df.groupby(
        "trade_date"
    )["return"]
    .rank(
        method="average",
        pct=True,
        ascending=True,
    )
)

rank_source_df[
    "extreme_return_reversal_rank"
] = (
    1
    -
    2
    * rank_source_df["return_rank"]
)


# ============================================================
# 12. 合并因子与未来收益拆解
# ============================================================

LABEL_COLUMNS = [
    "next_close_to_close",
    "next_overnight",
    "next_intraday",
    "next_open_to_open",
]

research_df = rank_source_df.merge(
    daily_df[
        [
            "stock",
            "trade_date",
        ]
        + LABEL_COLUMNS
    ],
    on=[
        "stock",
        "trade_date",
    ],
    how="left",
    validate="one_to_one",
)

research_df = (
    research_df
    .sort_values(
        [
            "trade_date",
            "stock",
        ]
    )
    .reset_index(drop=True)
)

print(
    "\n研究面板规模：",
    research_df.shape,
)

print(
    "研究交易日数量：",
    research_df[
        "trade_date"
    ].nunique(),
)


# ============================================================
# 13. 保存因子和标签
# ============================================================

factor_save_df = (
    research_df[
        [
            "stock",
            "trade_date",
            "return",
            "return_rank",
            "extreme_return_reversal_rank",
        ]
        + LABEL_COLUMNS
    ]
    .drop_duplicates(
        subset=[
            "stock",
            "trade_date",
        ],
        keep="last",
    )
)

factor_save_df.to_csv(
    FACTOR_SAVE_PATH,
    index=False,
    encoding="utf-8-sig",
)

print(
    "\n因子与可交易标签已保存：",
    FACTOR_SAVE_PATH,
)


# ============================================================
# 14. 通用横截面IC函数
# ============================================================

def calculate_rank_ic(
    dataframe,
    factor_name,
    label_name,
    sample_name,
    start_date,
    end_date,
    min_stock_num=30,
):

    test_df = (
        dataframe[
            (
                dataframe["trade_date"]
                >= start_date
            )
            &
            (
                dataframe["trade_date"]
                <= end_date
            )
        ][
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

    ic_records = []

    for trade_date, group in (
        test_df.groupby(
            "trade_date"
        )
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
                "sample_name":
                    sample_name,
                "trade_date":
                    trade_date,
                "factor_name":
                    factor_name,
                "label_name":
                    label_name,
                "stock_count":
                    len(group),
                "ic":
                    ic,
                "p_value":
                    p_value,
            }
        )

    ic_detail_df = pd.DataFrame(
        ic_records
    )

    if ic_detail_df.empty:

        summary_record = {
            "sample_name":
                sample_name,
            "factor_name":
                factor_name,
            "label_name":
                label_name,
            "valid_periods": 0,
            "mean_ic": np.nan,
            "ic_std": np.nan,
            "icir": np.nan,
            "positive_ic_ratio":
                np.nan,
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
        or np.isclose(
            ic_std,
            0,
        )
    ):

        icir = np.nan

    else:

        icir = (
            mean_ic
            / ic_std
        )

    positive_ic_ratio = (
        ic_detail_df["ic"] > 0
    ).mean()

    summary_record = {
        "sample_name":
            sample_name,
        "factor_name":
            factor_name,
        "label_name":
            label_name,
        "valid_periods":
            len(ic_detail_df),
        "mean_ic":
            mean_ic,
        "ic_std":
            ic_std,
        "icir":
            icir,
        "positive_ic_ratio":
            positive_ic_ratio,
    }

    return (
        summary_record,
        ic_detail_df,
    )


# ============================================================
# 15. 批量计算全部标签和样本阶段
# ============================================================

factor_name = (
    "extreme_return_reversal_rank"
)

summary_records = []
all_ic_detail = []

for sample_name, (
    start_date,
    end_date,
) in SAMPLE_PERIODS.items():

    for label_name in LABEL_COLUMNS:

        (
            summary_record,
            ic_detail_df,
        ) = calculate_rank_ic(
            dataframe=research_df,
            factor_name=factor_name,
            label_name=label_name,
            sample_name=sample_name,
            start_date=start_date,
            end_date=end_date,
            min_stock_num=MIN_STOCK_NUM,
        )

        summary_records.append(
            summary_record
        )

        if not ic_detail_df.empty:

            all_ic_detail.append(
                ic_detail_df
            )


# ============================================================
# 16. 保存IC结果
# ============================================================

summary_df = pd.DataFrame(
    summary_records
)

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
# 17. 输出全样本收益来源拆解
# ============================================================

full_sample_summary = (
    summary_df[
        summary_df["sample_name"]
        == "full_2015_2024"
    ]
    .copy()
)

print("\n")
print("=" * 110)
print(
    "Extreme Reversal Return "
    "Decomposition: Full Sample"
)
print("=" * 110)

print(
    full_sample_summary[
        [
            "label_name",
            "valid_periods",
            "mean_ic",
            "ic_std",
            "icir",
            "positive_ic_ratio",
        ]
    ].to_string(
        index=False,
        formatters={
            "mean_ic":
                lambda value:
                f"{value:.6f}",
            "ic_std":
                lambda value:
                f"{value:.6f}",
            "icir":
                lambda value:
                f"{value:.6f}",
            "positive_ic_ratio":
                lambda value:
                f"{value:.2%}",
        },
    )
)

print("=" * 110)


# ============================================================
# 18. 输出次日日内收益分阶段结果
# ============================================================

intraday_stage_summary = (
    summary_df[
        summary_df["label_name"]
        == "next_intraday"
    ]
    .copy()
)

print("\n")
print("=" * 110)
print(
    "Next Intraday Tradable IC "
    "Stage Stability"
)
print("=" * 110)

print(
    intraday_stage_summary[
        [
            "sample_name",
            "valid_periods",
            "mean_ic",
            "ic_std",
            "icir",
            "positive_ic_ratio",
        ]
    ].to_string(
        index=False,
        formatters={
            "mean_ic":
                lambda value:
                f"{value:.6f}",
            "ic_std":
                lambda value:
                f"{value:.6f}",
            "icir":
                lambda value:
                f"{value:.6f}",
            "positive_ic_ratio":
                lambda value:
                f"{value:.2%}",
        },
    )
)

print("=" * 110)


# ============================================================
# 19. 构造Q1-Q5分层函数
# ============================================================
# 当前反转因子：
#
# Q1 = 因子最低，即当日涨幅较高
# Q5 = 因子最高，即当日跌幅较大
#
# 如果反转有效：
# Q5收益应高于Q1。

def assign_quantile_group(
    factor_series,
):

    result = pd.Series(
        np.nan,
        index=factor_series.index,
        dtype="object",
    )

    valid_series = (
        factor_series.dropna()
    )

    if (
        len(valid_series)
        < MIN_STOCK_NUM
    ):

        return result

    if (
        valid_series.nunique()
        < QUANTILE_NUM
    ):

        return result

    ranked_series = (
        valid_series.rank(
            method="first",
            ascending=True,
        )
    )

    try:

        assigned_group = pd.qcut(
            ranked_series,
            q=QUANTILE_NUM,
            labels=GROUP_LABELS,
        )

        result.loc[
            valid_series.index
        ] = (
            assigned_group
            .astype(str)
        )

    except ValueError:

        return result

    return result


# ============================================================
# 20. 次日日内收益Q1-Q5
# ============================================================

quantile_df = (
    research_df[
        [
            "trade_date",
            "stock",
            factor_name,
            "next_intraday",
        ]
    ]
    .dropna()
    .copy()
)

quantile_df["group"] = (
    quantile_df.groupby(
        "trade_date",
        group_keys=False,
    )[factor_name]
    .apply(
        assign_quantile_group
    )
)

quantile_df = quantile_df.dropna(
    subset=[
        "group",
    ]
)

quantile_df["group"] = (
    pd.Categorical(
        quantile_df["group"],
        categories=GROUP_LABELS,
        ordered=True,
    )
)

daily_group_return = (
    quantile_df.groupby(
        [
            "trade_date",
            "group",
        ],
        observed=True,
    )["next_intraday"]
    .mean()
    .reset_index()
)

group_return = (
    daily_group_return.groupby(
        "group",
        observed=True,
    )["next_intraday"]
    .mean()
    .reindex(
        GROUP_LABELS
    )
)

group_return_df = (
    group_return
    .rename(
        "mean_next_intraday"
    )
    .reset_index()
)

group_return_df.to_csv(
    GROUP_RETURN_SAVE_PATH,
    index=False,
    encoding="utf-8-sig",
)

print("\n")
print("=" * 110)
print(
    "Next Intraday Q1-Q5 Return"
)
print("=" * 110)

for group_name, value in (
    group_return.items()
):

    print(
        f"{group_name}: "
        f"{value:.6f} "
        f"({value:.4%})"
    )


# ============================================================
# 21. Long-Short
# ============================================================
# 因子越高代表当日跌幅越大。
#
# 理论反转组合：
# 做多Q5
# 做空Q1

if (
    pd.notna(
        group_return.loc["Q1"]
    )
    and pd.notna(
        group_return.loc["Q5"]
    )
):

    long_short = (
        group_return.loc["Q5"]
        -
        group_return.loc["Q1"]
    )

    print(
        "\nLong-Short（Q5 - Q1）：",
        f"{long_short:.6f}",
        f"({long_short:.4%})",
    )

else:

    print(
        "\n无法计算Long-Short。"
    )


# ============================================================
# 22. 输出解释
# ============================================================

print("\n")
print("=" * 110)
print("Interpretation Guide")
print("=" * 110)

print(
    "next_close_to_close："
    "此前的研究标签，包含隔夜和日内收益，"
    "但不能按t日收盘价严格成交。"
)

print(
    "next_overnight："
    "反转收益在次日开盘前已经发生的部分，"
    "通常无法在次日开盘后捕获。"
)

print(
    "next_intraday："
    "次日开盘买入、次日收盘卖出的近似可交易收益。"
)

print(
    "next_open_to_open："
    "次日开盘买入、再下一日开盘卖出的"
    "一日可持有收益。"
)

print(
    "\n如果next_overnight IC较强而"
    "next_intraday IC接近0，"
    "说明反转主要通过开盘跳空实现。"
)

print(
    "如果next_intraday IC仍然显著为正，"
    "说明次日开盘后仍有可捕获的日内反转。"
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
    "分层结果已保存：",
    GROUP_RETURN_SAVE_PATH,
)

print(
    "\n短期反转可交易性拆解完成。"
)
