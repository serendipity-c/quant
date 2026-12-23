import os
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
    / "return_stability_factor_10y.csv"
)

SUMMARY_SAVE_PATH = (
    Path("research_results")
    / "return_stability_10y_summary.csv"
)

IC_DETAIL_SAVE_PATH = (
    Path("research_results")
    / "return_stability_10y_ic_detail.csv"
)

FACTOR_PANEL_SAVE_PATH = (
    Path("research_results")
    / "return_stability_10y_dynamic_panel.csv"
)

LOOKBACK_WINDOW = 20

FORWARD_WINDOWS = [
    1,
    5,
    20,
    60,
]

MIN_STOCK_NUM = 30

# 现有因子库参考值
LIBRARY_RANK_IC = 0.041
LIBRARY_RANK_ICIR = 0.1758


# ============================================================
# 1. 样本区间定义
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
# 2. 创建目录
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
# 4. 检查文件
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
# 5. 读取历史股票行情并集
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

print("=" * 90)
print("Return Stability 10-Year Replication")
print("=" * 90)

print(
    "历史行情规模：",
    daily_df.shape,
)

print(
    "历史股票数量：",
    daily_df[
        "stock"
    ].nunique(),
)

print(
    "历史行情日期范围：",
    daily_df[
        "trade_date"
    ].min(),
    "至",
    daily_df[
        "trade_date"
    ].max(),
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

required_membership_columns = {
    "stock",
    "trade_date",
}

missing_membership_columns = (
    required_membership_columns
    - set(membership_df.columns)
)

if missing_membership_columns:

    raise ValueError(
        "动态成员表缺少字段："
        f"{missing_membership_columns}"
    )

membership_df["stock"] = (
    membership_df["stock"]
    .astype(str)
)

membership_df["trade_date"] = (
    clean_date_series(
        membership_df[
            "trade_date"
        ]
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

print(
    "动态成员股票并集：",
    membership_df[
        "stock"
    ].nunique(),
)


# ============================================================
# 7. 在完整历史行情上计算日收益率
# ============================================================
# 必须在完整历史股票序列上计算，
# 不能先把非HS300时期删除。
#
# 否则某股票刚进入HS300后的前19日
# 无法得到20日滚动波动率。

daily_df["return"] = (
    daily_df.groupby(
        "stock"
    )["close"]
    .pct_change(
        fill_method=None
    )
)


# ============================================================
# 8. 构造Return Stability Factor
# ============================================================
# 小组因子库公式：
#
# Return_Stability_Factor
# =
# -TS_STD(return, 20)
#
# 低波动率股票拥有更高因子值。

daily_df[
    "return_stability_factor"
] = (
    -daily_df.groupby(
        "stock"
    )["return"]
    .transform(
        lambda series:
        series.rolling(
            window=LOOKBACK_WINDOW,
            min_periods=LOOKBACK_WINDOW,
        ).std()
    )
)


# ============================================================
# 9. 构造未来收益
# ============================================================
# 当前研究标签：
#
# close(t+h) / close(t) - 1
#
# 这里先作为因子评价标签。
# 正式策略回测应改用t+1可交易价格。

for forward_window in FORWARD_WINDOWS:

    label_name = (
        f"future_return"
        f"{forward_window}"
    )

    daily_df[label_name] = (
        daily_df.groupby(
            "stock"
        )["close"]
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
# 10. 保存完整历史因子
# ============================================================

factor_save_columns = [
    "stock",
    "trade_date",
    "return",
    "return_stability_factor",
]

factor_save_df = (
    daily_df[
        factor_save_columns
    ]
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
    "\n十年Return Stability因子已保存：",
    FACTOR_SAVE_PATH,
)


# ============================================================
# 11. 按当日真实HS300成员过滤
# ============================================================

label_columns = [
    f"future_return{window}"
    for window in FORWARD_WINDOWS
]

research_columns = [
    "stock",
    "trade_date",
    "return",
    "return_stability_factor",
] + label_columns

research_source_df = (
    daily_df[
        research_columns
    ]
    .copy()
)

research_df = membership_df.merge(
    research_source_df,
    on=[
        "stock",
        "trade_date",
    ],
    how="inner",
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

research_df.to_csv(
    FACTOR_PANEL_SAVE_PATH,
    index=False,
    encoding="utf-8-sig",
)

print(
    "\n动态成员过滤后研究面板规模：",
    research_df.shape,
)

print(
    "研究面板已保存：",
    FACTOR_PANEL_SAVE_PATH,
)


# ============================================================
# 12. 获取市场交易日序列
# ============================================================

all_trade_dates = (
    research_df[
        "trade_date"
    ]
    .drop_duplicates()
    .sort_values()
    .tolist()
)

trade_date_position = {
    trade_date: position
    for position, trade_date
    in enumerate(all_trade_dates)
}

print(
    "\n研究交易日数量：",
    len(all_trade_dates),
)


# ============================================================
# 13. 创建非重叠截面日期
# ============================================================
# 对H日标签，每隔H个市场交易日取样。
#
# Future1：每天
# Future5：每5个交易日
# Future20：每20个交易日
# Future60：每60个交易日

non_overlap_date_sets = {}

for forward_window in FORWARD_WINDOWS:

    selected_dates = (
        all_trade_dates[
            ::forward_window
        ]
    )

    non_overlap_date_sets[
        forward_window
    ] = set(
        selected_dates
    )

    print(
        f"FutureReturn{forward_window} "
        f"非重叠候选截面数："
        f"{len(selected_dates)}"
    )


# ============================================================
# 14. 通用Rank IC函数
# ============================================================

def calculate_rank_ic(
    dataframe,
    factor_name,
    label_name,
    sample_name,
    overlap_type,
    selected_dates=None,
    start_date=None,
    end_date=None,
    min_stock_num=30,
):

    test_df = dataframe.copy()

    if start_date is not None:

        test_df = test_df[
            test_df["trade_date"]
            >= start_date
        ]

    if end_date is not None:

        test_df = test_df[
            test_df["trade_date"]
            <= end_date
        ]

    if selected_dates is not None:

        test_df = test_df[
            test_df["trade_date"]
            .isin(selected_dates)
        ]

    test_df = (
        test_df[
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

    records = []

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

        records.append(
            {
                "sample_name":
                    sample_name,
                "overlap_type":
                    overlap_type,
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
        records
    )

    if ic_detail_df.empty:

        summary_record = {
            "sample_name": sample_name,
            "overlap_type":
                overlap_type,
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
        ic_detail_df[
            "ic"
        ].mean()
    )

    ic_std = (
        ic_detail_df[
            "ic"
        ].std(ddof=1)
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
        ic_detail_df[
            "ic"
        ] > 0
    ).mean()

    summary_record = {
        "sample_name":
            sample_name,
        "overlap_type":
            overlap_type,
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
# 15. 批量运行全部检验
# ============================================================

factor_name = (
    "return_stability_factor"
)

summary_records = []
all_ic_detail_list = []

for sample_name, (
    sample_start,
    sample_end,
) in SAMPLE_PERIODS.items():

    for forward_window in (
        FORWARD_WINDOWS
    ):

        label_name = (
            f"future_return"
            f"{forward_window}"
        )

        # ----------------------------------------------------
        # A. 高频观察结果
        # ----------------------------------------------------
        # Future1无重叠。
        # Future5/20/60属于重叠标签，
        # 用于观察信号的日常稳定性。

        (
            overlapping_summary,
            overlapping_detail,
        ) = calculate_rank_ic(
            dataframe=research_df,
            factor_name=factor_name,
            label_name=label_name,
            sample_name=sample_name,
            overlap_type=(
                "daily_observation"
            ),
            selected_dates=None,
            start_date=sample_start,
            end_date=sample_end,
            min_stock_num=MIN_STOCK_NUM,
        )

        summary_records.append(
            overlapping_summary
        )

        if not overlapping_detail.empty:

            all_ic_detail_list.append(
                overlapping_detail
            )

        # ----------------------------------------------------
        # B. 严格非重叠结果
        # ----------------------------------------------------

        (
            non_overlap_summary,
            non_overlap_detail,
        ) = calculate_rank_ic(
            dataframe=research_df,
            factor_name=factor_name,
            label_name=label_name,
            sample_name=sample_name,
            overlap_type=(
                f"non_overlap_"
                f"{forward_window}d"
            ),
            selected_dates=(
                non_overlap_date_sets[
                    forward_window
                ]
            ),
            start_date=sample_start,
            end_date=sample_end,
            min_stock_num=MIN_STOCK_NUM,
        )

        summary_records.append(
            non_overlap_summary
        )

        if not non_overlap_detail.empty:

            all_ic_detail_list.append(
                non_overlap_detail
            )


# ============================================================
# 16. 汇总和保存结果
# ============================================================

summary_df = pd.DataFrame(
    summary_records
)

summary_df = summary_df[
    [
        "sample_name",
        "overlap_type",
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

if all_ic_detail_list:

    all_ic_detail_df = pd.concat(
        all_ic_detail_list,
        ignore_index=True,
    )

    all_ic_detail_df.to_csv(
        IC_DETAIL_SAVE_PATH,
        index=False,
        encoding="utf-8-sig",
    )


# ============================================================
# 17. 输出全样本非重叠结果
# ============================================================

full_non_overlap_df = (
    summary_df[
        (
            summary_df[
                "sample_name"
            ]
            == "full_2015_2024"
        )
        &
        (
            summary_df[
                "overlap_type"
            ]
            .str.startswith(
                "non_overlap"
            )
        )
    ]
    .copy()
)

print("\n")
print("=" * 105)
print(
    "Full Sample Non-Overlapping "
    "IC Decay"
)
print("=" * 105)

print(
    full_non_overlap_df[
        [
            "label_name",
            "overlap_type",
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

print("=" * 105)


# ============================================================
# 18. 输出分阶段FutureReturn1
# ============================================================

future1_stage_df = (
    summary_df[
        (
            summary_df[
                "label_name"
            ]
            == "future_return1"
        )
        &
        (
            summary_df[
                "overlap_type"
            ]
            == "non_overlap_1d"
        )
    ]
    .copy()
)

print("\n")
print("=" * 105)
print(
    "FutureReturn1 Stage Stability"
)
print("=" * 105)

print(
    future1_stage_df[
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

print("=" * 105)


# ============================================================
# 19. 与现有因子库参考值比较
# ============================================================

comparison_df = (
    summary_df[
        summary_df[
            "sample_name"
        ]
        == "full_2015_2024"
    ]
    .copy()
)

comparison_df[
    "ic_distance"
] = (
    comparison_df[
        "mean_ic"
    ]
    - LIBRARY_RANK_IC
).abs()

comparison_df[
    "icir_distance"
] = (
    comparison_df[
        "icir"
    ]
    - LIBRARY_RANK_ICIR
).abs()

comparison_df[
    "combined_distance"
] = (
    comparison_df[
        "ic_distance"
    ]
    +
    comparison_df[
        "icir_distance"
    ]
)

valid_comparison_df = (
    comparison_df.dropna(
        subset=[
            "combined_distance"
        ]
    )
)

if not valid_comparison_df.empty:

    closest_row = (
        valid_comparison_df
        .sort_values(
            "combined_distance"
        )
        .iloc[0]
    )

    print(
        "\n现有因子库参考："
    )

    print(
        f"Rank IC   = "
        f"{LIBRARY_RANK_IC:.4f}"
    )

    print(
        f"Rank ICIR = "
        f"{LIBRARY_RANK_ICIR:.4f}"
    )

    print(
        "\n十年复现中最接近口径："
    )

    print(
        "Label：",
        closest_row[
            "label_name"
        ],
    )

    print(
        "Overlap Type：",
        closest_row[
            "overlap_type"
        ],
    )

    print(
        "Mean IC：",
        f"{closest_row['mean_ic']:.6f}",
    )

    print(
        "ICIR：",
        f"{closest_row['icir']:.6f}",
    )


# ============================================================
# 20. 最终输出
# ============================================================

print(
    "\n汇总结果已保存：",
    SUMMARY_SAVE_PATH,
)

print(
    "IC明细已保存：",
    IC_DETAIL_SAVE_PATH,
)

print(
    "\nReturn Stability十年复现完成。"
)