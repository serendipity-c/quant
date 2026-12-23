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
    / "extreme_return_reversal_rank_10y.csv"
)

RESEARCH_PANEL_SAVE_PATH = (
    Path("research_results")
    / "extreme_return_reversal_10y_dynamic_panel.csv"
)

SUMMARY_SAVE_PATH = (
    Path("research_results")
    / "extreme_return_reversal_10y_summary.csv"
)

IC_DETAIL_SAVE_PATH = (
    Path("research_results")
    / "extreme_return_reversal_10y_ic_detail.csv"
)

# 小组因子库参考值
LIBRARY_RANK_IC = 0.0282
LIBRARY_RANK_ICIR = 0.1463

FORWARD_WINDOWS = [
    1,
    5,
    20,
    60,
]

MIN_STOCK_NUM = 30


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
# 3. 通用函数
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

print("=" * 100)
print(
    "Extreme Return Reversal "
    "10-Year Replication"
)
print("=" * 100)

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
# 6. 读取每日动态HS300成员表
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

print(
    "动态成员股票并集：",
    membership_df[
        "stock"
    ].nunique(),
)


# ============================================================
# 7. 在完整历史上计算日收益率
# ============================================================
# 优先使用复权后的close计算。
#
# 如果你的hs300_daily_all_stocks.csv中的close
# 是不复权价格，则后续应进一步补充复权因子。
#
# 当前先保持和此前研究框架一致。

daily_df["return"] = (
    daily_df.groupby(
        "stock"
    )["close"]
    .pct_change(
        fill_method=None
    )
)


# ============================================================
# 8. 暂时合并成员资格用于当日截面排名
# ============================================================
# RANK(return)应当在当日真实HS300成分股中计算，
# 而不是在十年历史股票并集中计算。
#
# 条件：
# 1. return先在股票完整历史上计算
# 2. 横截面Rank只在当日HS300成员中计算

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
    .sort_values(
        [
            "trade_date",
            "stock",
        ]
    )
    .reset_index(drop=True)
)


# ============================================================
# 9. 计算当日收益横截面排名
# ============================================================
# ascending=True：
# 当日跌幅最大的股票rank接近0
# 当日涨幅最大的股票rank接近1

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


# ============================================================
# 10. 构造极端收益反转因子
# ============================================================
# 因子库公式：
#
# 1 - 2 × RANK(return)
#
# 跌幅最大的股票：
# rank约为0，因子约为+1
#
# 涨幅最大的股票：
# rank约为1，因子约为-1
#
# 正IC表示：
# 当日跌幅越大，未来收益越高。

rank_source_df[
    "extreme_return_reversal_rank"
] = (
    1
    -
    2
    * rank_source_df["return_rank"]
)


# ============================================================
# 11. 在完整股票历史上构造未来收益
# ============================================================
# 不能在动态面板内shift。
#
# 若股票未来被调出HS300，
# 仍应使用其真实未来价格计算标签，
# 否则会错误截断持有期收益。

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
# 12. 合并因子与未来收益
# ============================================================

label_columns = [
    f"future_return{window}"
    for window in FORWARD_WINDOWS
]

research_df = rank_source_df.merge(
    daily_df[
        [
            "stock",
            "trade_date",
        ]
        + label_columns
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
    "\n因子研究面板规模：",
    research_df.shape,
)

print(
    "研究日期数量：",
    research_df[
        "trade_date"
    ].nunique(),
)


# ============================================================
# 13. 保存因子到因子库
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

research_df.to_csv(
    RESEARCH_PANEL_SAVE_PATH,
    index=False,
    encoding="utf-8-sig",
)

print(
    "\n十年短期反转因子已保存：",
    FACTOR_SAVE_PATH,
)

print(
    "研究面板已保存：",
    RESEARCH_PANEL_SAVE_PATH,
)


# ============================================================
# 14. 获取统一市场交易日序列
# ============================================================

all_trade_dates = (
    research_df[
        "trade_date"
    ]
    .drop_duplicates()
    .sort_values()
    .tolist()
)

print(
    "\n研究交易日数量：",
    len(all_trade_dates),
)


# ============================================================
# 15. 创建非重叠日期集合
# ============================================================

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
# 16. 通用横截面Rank IC函数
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
        ic_records
    )

    if ic_detail_df.empty:

        summary_record = {
            "sample_name":
                sample_name,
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
# 17. 批量计算所有口径
# ============================================================

factor_name = (
    "extreme_return_reversal_rank"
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
        # A. 日频观察口径
        # ----------------------------------------------------
        # 用于和现有小组因子库结果对齐。
        #
        # Future1不存在标签重叠。
        # Future5、Future20、Future60存在重叠。

        (
            daily_summary,
            daily_detail,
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
            daily_summary
        )

        if not daily_detail.empty:

            all_ic_detail_list.append(
                daily_detail
            )

        # ----------------------------------------------------
        # B. 非重叠口径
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
# 18. 汇总和保存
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
# 19. 输出全样本非重叠IC期限结构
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
print("=" * 110)
print(
    "Extreme Return Reversal "
    "Non-Overlapping IC Profile"
)
print("=" * 110)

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

print("=" * 110)


# ============================================================
# 20. 输出FutureReturn1分阶段稳定性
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
print("=" * 110)
print(
    "Extreme Return Reversal "
    "FutureReturn1 Stage Stability"
)
print("=" * 110)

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

print("=" * 110)


# ============================================================
# 21. 与因子库参考值比较
# ============================================================

full_sample_df = (
    summary_df[
        summary_df[
            "sample_name"
        ]
        == "full_2015_2024"
    ]
    .copy()
)

full_sample_df[
    "ic_distance"
] = (
    full_sample_df[
        "mean_ic"
    ]
    - LIBRARY_RANK_IC
).abs()

full_sample_df[
    "icir_distance"
] = (
    full_sample_df[
        "icir"
    ]
    - LIBRARY_RANK_ICIR
).abs()

full_sample_df[
    "combined_distance"
] = (
    full_sample_df[
        "ic_distance"
    ]
    +
    full_sample_df[
        "icir_distance"
    ]
)

valid_comparison_df = (
    full_sample_df.dropna(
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
        "\n小组因子库参考："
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
# 22. 最终输出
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
    "\nExtreme Return Reversal "
    "十年复现完成。"
)
