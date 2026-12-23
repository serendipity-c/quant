import os
import time
import numpy as np
import pandas as pd
import tushare as ts
from scipy.stats import spearmanr
from sklearn.linear_model import LinearRegression


# ============================================================
# 0. 参数配置
# ============================================================

TOKEN = "74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a"

RAW_DATA_PATH = "data/hs300_raw.csv"

TURNOVER_FACTOR_PATH = (
    "factor_library/turnover20.csv"
)

VOLATILITY_FACTOR_PATH = (
    "factor_library/volatility20.csv"
)

MARKET_CAP_CACHE_PATH = (
    "data/hs300_monthly_market_cap.csv"
)

NEUTRAL_FACTOR_SAVE_PATH = (
    "factor_library/"
    "turnover20_neutralized_factors.csv"
)

RESULT_SAVE_PATH = (
    "research_results/"
    "turnover20_attribution_summary.csv"
)

IC_DETAIL_SAVE_PATH = (
    "research_results/"
    "turnover20_attribution_monthly_ic.csv"
)

START_DATE = "20230101"
END_DATE = "20241231"

FORWARD_WINDOW = 60
MIN_STOCK_NUM = 30


# ============================================================
# 1. 创建目录
# ============================================================

os.makedirs(
    "data",
    exist_ok=True,
)

os.makedirs(
    "factor_library",
    exist_ok=True,
)

os.makedirs(
    "research_results",
    exist_ok=True,
)


# ============================================================
# 2. 初始化 Tushare
# ============================================================

ts.set_token(TOKEN)

pro = ts.pro_api()


# ============================================================
# 3. 读取HS300行情数据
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
        "HS300行情数据缺少字段："
        f"{missing_columns}"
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

df["stock"] = (
    df["stock"]
    .astype(str)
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
    "HS300行情数据规模：",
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
# 4. 读取因子库中的Turnover20
# ============================================================

turnover_df = pd.read_csv(
    TURNOVER_FACTOR_PATH,
    dtype={
        "stock": str,
        "trade_date": str,
    },
)

turnover_df["trade_date"] = (
    turnover_df["trade_date"]
    .astype(str)
    .str.replace(
        ".0",
        "",
        regex=False,
    )
    .str.zfill(8)
)

turnover_df["turnover20"] = pd.to_numeric(
    turnover_df["turnover20"],
    errors="coerce",
)

turnover_df = (
    turnover_df[
        [
            "stock",
            "trade_date",
            "turnover20",
        ]
    ]
    .drop_duplicates(
        subset=[
            "stock",
            "trade_date",
        ],
        keep="last",
    )
)

print(
    "\nTurnover20数据规模：",
    turnover_df.shape,
)


# ============================================================
# 5. 读取因子库中的Volatility20
# ============================================================

volatility_df = pd.read_csv(
    VOLATILITY_FACTOR_PATH,
    dtype={
        "stock": str,
        "trade_date": str,
    },
)

volatility_df["trade_date"] = (
    volatility_df["trade_date"]
    .astype(str)
    .str.replace(
        ".0",
        "",
        regex=False,
    )
    .str.zfill(8)
)

volatility_df["volatility20"] = (
    pd.to_numeric(
        volatility_df["volatility20"],
        errors="coerce",
    )
)

volatility_df = (
    volatility_df[
        [
            "stock",
            "trade_date",
            "volatility20",
        ]
    ]
    .drop_duplicates(
        subset=[
            "stock",
            "trade_date",
        ],
        keep="last",
    )
)

print(
    "Volatility20数据规模：",
    volatility_df.shape,
)


# ============================================================
# 6. 合并行情和两个因子
# ============================================================

df = df.merge(
    turnover_df,
    on=[
        "stock",
        "trade_date",
    ],
    how="left",
    validate="one_to_one",
)

df = df.merge(
    volatility_df,
    on=[
        "stock",
        "trade_date",
    ],
    how="left",
    validate="one_to_one",
)

df = (
    df.sort_values(
        [
            "stock",
            "trade_date",
        ]
    )
    .reset_index(drop=True)
)

print(
    "\n因子合并后数据规模：",
    df.shape,
)

print(
    "Turnover20缺失比例：",
    f"{df['turnover20'].isna().mean():.2%}",
)

print(
    "Volatility20缺失比例：",
    f"{df['volatility20'].isna().mean():.2%}",
)


# ============================================================
# 7. 构造FutureReturn60
# ============================================================
# 当前定义：
# FutureReturn60(t)
# =
# Close(t+60) / Close(t) - 1
#
# 这仍然是研究标签，不是严格可交易回测。
# 正式回测应考虑下一交易日开盘建仓。

df["future_return60"] = (
    df.groupby("stock")["close"]
    .transform(
        lambda series: (
            series.shift(-FORWARD_WINDOW)
            / series
            - 1
        )
    )
)


# ============================================================
# 8. 构造月末截面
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

monthly_df = monthly_df[
    [
        "stock",
        "trade_date",
        "month",
        "turnover20",
        "volatility20",
        "future_return60",
    ]
]

print(
    "\n月末截面数据规模：",
    monthly_df.shape,
)

print(
    "月末截面月份数量：",
    monthly_df["month"].nunique(),
)

month_end_dates = sorted(
    monthly_df["trade_date"]
    .dropna()
    .unique()
)

print(
    "月末日期数量：",
    len(month_end_dates),
)


# ============================================================
# 9. 获取各个月末对应的历史市值
# ============================================================
# 不能用最新日期市值匹配所有历史月份。
# 必须使用每个月末当时可得的total_mv。

if os.path.exists(
    MARKET_CAP_CACHE_PATH
):

    print(
        "\n检测到历史市值缓存，直接读取：",
        MARKET_CAP_CACHE_PATH,
    )

    market_cap_df = pd.read_csv(
        MARKET_CAP_CACHE_PATH,
        dtype={
            "stock": str,
            "trade_date": str,
        },
    )

else:

    print(
        "\n未检测到历史市值缓存，"
        "开始获取各个月末市值。"
    )

    market_cap_list = []

    for index, trade_date in enumerate(
        month_end_dates,
        start=1,
    ):

        print(
            f"[{index}/{len(month_end_dates)}] "
            f"获取市值：{trade_date}"
        )

        try:
            tmp = pro.daily_basic(
                trade_date=trade_date,
                fields=(
                    "ts_code,"
                    "trade_date,"
                    "total_mv"
                ),
            )

            if tmp is None or tmp.empty:
                print(
                    "该日期无市值数据：",
                    trade_date,
                )
                continue

            tmp = tmp.rename(
                columns={
                    "ts_code": "stock",
                }
            )

            market_cap_list.append(
                tmp[
                    [
                        "stock",
                        "trade_date",
                        "total_mv",
                    ]
                ]
            )

            time.sleep(0.10)

        except Exception as error:

            print(
                f"{trade_date} 市值下载失败："
                f"{error}"
            )

    if not market_cap_list:
        raise RuntimeError(
            "没有获取到任何历史市值数据。"
        )

    market_cap_df = pd.concat(
        market_cap_list,
        ignore_index=True,
    )

    market_cap_df.to_csv(
        MARKET_CAP_CACHE_PATH,
        index=False,
        encoding="utf-8-sig",
    )

    print(
        "历史市值已保存：",
        MARKET_CAP_CACHE_PATH,
    )


# ============================================================
# 10. 清洗历史市值
# ============================================================

market_cap_df["trade_date"] = (
    market_cap_df["trade_date"]
    .astype(str)
    .str.replace(
        ".0",
        "",
        regex=False,
    )
    .str.zfill(8)
)

market_cap_df["stock"] = (
    market_cap_df["stock"]
    .astype(str)
)

market_cap_df["total_mv"] = (
    pd.to_numeric(
        market_cap_df["total_mv"],
        errors="coerce",
    )
)

market_cap_df = (
    market_cap_df[
        market_cap_df["total_mv"] > 0
    ]
    .drop_duplicates(
        subset=[
            "stock",
            "trade_date",
        ],
        keep="last",
    )
)

market_cap_df["log_mv"] = np.log(
    market_cap_df["total_mv"]
)

print(
    "\n历史市值数据规模：",
    market_cap_df.shape,
)


# ============================================================
# 11. 获取行业数据
# ============================================================

industry_df = pro.stock_basic(
    exchange="",
    list_status="L",
    fields=(
        "ts_code,"
        "industry"
    ),
)

industry_df = industry_df.rename(
    columns={
        "ts_code": "stock",
    }
)

industry_df["stock"] = (
    industry_df["stock"]
    .astype(str)
)

industry_df = (
    industry_df[
        [
            "stock",
            "industry",
        ]
    ]
    .drop_duplicates(
        subset=["stock"],
        keep="last",
    )
)

print(
    "行业数据规模：",
    industry_df.shape,
)


# ============================================================
# 12. 合并月末因子、市值和行业
# ============================================================

monthly_df = monthly_df.merge(
    market_cap_df[
        [
            "stock",
            "trade_date",
            "log_mv",
        ]
    ],
    on=[
        "stock",
        "trade_date",
    ],
    how="left",
    validate="one_to_one",
)

monthly_df = monthly_df.merge(
    industry_df,
    on="stock",
    how="left",
    validate="many_to_one",
)

print(
    "\n月末数据合并后规模：",
    monthly_df.shape,
)

print(
    "LogMV缺失比例：",
    f"{monthly_df['log_mv'].isna().mean():.2%}",
)

print(
    "Industry缺失比例：",
    f"{monthly_df['industry'].isna().mean():.2%}",
)


# ============================================================
# 13. 通用月频IC函数
# ============================================================

def calc_monthly_ic(
    dataframe,
    factor_name,
    label_name="future_return60",
    min_stock_num=30,
):
    """
    对月末横截面逐月计算Spearman Rank IC。

    返回：
    mean_ic
    ic_std
    icir
    negative_ratio
    ic_detail_df
    """

    records = []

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

        records.append(
            {
                "trade_date": trade_date,
                "factor_name": factor_name,
                "stock_count": len(group),
                "ic": ic,
                "p_value": p_value,
            }
        )

    ic_detail_df = pd.DataFrame(
        records
    )

    if ic_detail_df.empty:

        return (
            np.nan,
            np.nan,
            np.nan,
            np.nan,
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

    negative_ratio = (
        ic_detail_df["ic"] < 0
    ).mean()

    return (
        mean_ic,
        ic_std,
        icir,
        negative_ratio,
        ic_detail_df,
    )


# ============================================================
# 14. 横截面线性回归残差函数
# ============================================================

def cross_section_residual(
    dataframe,
    y_column,
    numeric_x_columns=None,
    industry_column=None,
    output_column="residual_factor",
    min_stock_num=30,
):
    """
    每个月末单独运行横截面OLS回归，并保存残差。

    模型：
    y
    =
    intercept
    + numeric controls
    + industry dummy variables
    + residual
    """

    if numeric_x_columns is None:
        numeric_x_columns = []

    residual_list = []

    for trade_date, group in (
        dataframe.groupby("trade_date")
    ):

        required_columns = (
            [y_column]
            + numeric_x_columns
        )

        if industry_column is not None:
            required_columns.append(
                industry_column
            )

        tmp = group.dropna(
            subset=required_columns
        ).copy()

        if len(tmp) < min_stock_num:
            continue

        x_parts = []

        if numeric_x_columns:

            numeric_x = (
                tmp[numeric_x_columns]
                .astype(float)
                .copy()
            )

            x_parts.append(numeric_x)

        if industry_column is not None:

            industry_dummy = (
                pd.get_dummies(
                    tmp[industry_column],
                    prefix="industry",
                    drop_first=True,
                    dtype=float,
                )
            )

            if not industry_dummy.empty:
                x_parts.append(
                    industry_dummy
                )

        if not x_parts:
            raise ValueError(
                "回归中没有任何解释变量。"
            )

        X = pd.concat(
            x_parts,
            axis=1,
        )

        X = X.astype(float)

        y = (
            tmp[y_column]
            .astype(float)
        )

        # 删除没有横截面变化的解释变量
        varying_columns = [
            column
            for column in X.columns
            if X[column].nunique() > 1
        ]

        X = X[varying_columns]

        if X.shape[1] == 0:
            continue

        model = LinearRegression(
            fit_intercept=True
        )

        model.fit(
            X,
            y,
        )

        predicted_y = model.predict(
            X
        )

        tmp[output_column] = (
            y
            - predicted_y
        )

        residual_list.append(
            tmp[
                [
                    "stock",
                    "trade_date",
                    output_column,
                ]
            ]
        )

    if not residual_list:
        raise RuntimeError(
            f"未成功生成因子："
            f"{output_column}"
        )

    residual_df = pd.concat(
        residual_list,
        ignore_index=True,
    )

    result_df = dataframe.merge(
        residual_df,
        on=[
            "stock",
            "trade_date",
        ],
        how="left",
        validate="one_to_one",
    )

    return result_df


# ============================================================
# 15. Version 1：原始Turnover20
# ============================================================

research_df = monthly_df.copy()


# ============================================================
# 16. Version 2：仅市值中性化
# ============================================================

research_df = cross_section_residual(
    dataframe=research_df,
    y_column="turnover20",
    numeric_x_columns=[
        "log_mv",
    ],
    industry_column=None,
    output_column=(
        "turnover_size_neutral"
    ),
    min_stock_num=MIN_STOCK_NUM,
)


# ============================================================
# 17. Version 3：仅行业中性化
# ============================================================

research_df = cross_section_residual(
    dataframe=research_df,
    y_column="turnover20",
    numeric_x_columns=[],
    industry_column="industry",
    output_column=(
        "turnover_industry_neutral"
    ),
    min_stock_num=MIN_STOCK_NUM,
)


# ============================================================
# 18. Version 4：行业+市值双重中性化
# ============================================================

research_df = cross_section_residual(
    dataframe=research_df,
    y_column="turnover20",
    numeric_x_columns=[
        "log_mv",
    ],
    industry_column="industry",
    output_column=(
        "turnover_industry_size_neutral"
    ),
    min_stock_num=MIN_STOCK_NUM,
)


# ============================================================
# 19. 构造同口径的Volatility纯因子
# ============================================================
# 先用行业 + 市值对Volatility20中性化。
# 后续Turnover增量检验应控制这个纯波动率因子，
# 而不是直接控制原始Volatility20。

research_df = cross_section_residual(
    dataframe=research_df,
    y_column="volatility20",
    numeric_x_columns=[
        "log_mv",
    ],
    industry_column="industry",
    output_column=(
        "volatility_industry_size_neutral"
    ),
    min_stock_num=MIN_STOCK_NUM,
)


# ============================================================
# 20. Version 5：控制行业、市值和Volatility20
# ============================================================
# 回归形式：
#
# Turnover20
# =
# Industry Dummy
# + LogMV
# + Pure Volatility20
# + Residual
#
# Residual代表Turnover20相对于行业、市值和
# Volatility20的增量信息。

research_df = cross_section_residual(
    dataframe=research_df,
    y_column="turnover20",
    numeric_x_columns=[
        "log_mv",
        "volatility_industry_size_neutral",
    ],
    industry_column="industry",
    output_column=(
        "turnover_incremental_alpha"
    ),
    min_stock_num=MIN_STOCK_NUM,
)


# ============================================================
# 21. 保存所有中性化因子
# ============================================================

neutral_factor_columns = [
    "stock",
    "trade_date",
    "month",
    "turnover20",
    "turnover_size_neutral",
    "turnover_industry_neutral",
    "turnover_industry_size_neutral",
    "volatility20",
    "volatility_industry_size_neutral",
    "turnover_incremental_alpha",
    "log_mv",
    "industry",
    "future_return60",
]

research_df[
    neutral_factor_columns
].to_csv(
    NEUTRAL_FACTOR_SAVE_PATH,
    index=False,
    encoding="utf-8-sig",
)

print(
    "\n所有中性化因子已保存：",
    NEUTRAL_FACTOR_SAVE_PATH,
)


# ============================================================
# 22. 批量计算五种版本的Monthly IC
# ============================================================

factor_versions = {
    "Raw Turnover20": (
        "turnover20"
    ),
    "Size Neutralized": (
        "turnover_size_neutral"
    ),
    "Industry Neutralized": (
        "turnover_industry_neutral"
    ),
    "Industry + Size Neutralized": (
        "turnover_industry_size_neutral"
    ),
    (
        "Industry + Size + "
        "Volatility Orthogonalized"
    ): (
        "turnover_incremental_alpha"
    ),
}

summary_records = []

all_ic_detail_list = []

for version_name, factor_column in (
    factor_versions.items()
):

    (
        mean_ic,
        ic_std,
        icir,
        negative_ratio,
        ic_detail_df,
    ) = calc_monthly_ic(
        dataframe=research_df,
        factor_name=factor_column,
        label_name="future_return60",
        min_stock_num=MIN_STOCK_NUM,
    )

    summary_records.append(
        {
            "version": version_name,
            "factor_column": (
                factor_column
            ),
            "valid_months": (
                len(ic_detail_df)
            ),
            "mean_ic": mean_ic,
            "ic_std": ic_std,
            "icir": icir,
            "negative_ic_ratio": (
                negative_ratio
            ),
        }
    )

    if not ic_detail_df.empty:

        ic_detail_df["version"] = (
            version_name
        )

        all_ic_detail_list.append(
            ic_detail_df
        )


# ============================================================
# 23. 输出和保存汇总表
# ============================================================

summary_df = pd.DataFrame(
    summary_records
)

summary_df.to_csv(
    RESULT_SAVE_PATH,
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


print("\n")
print("=" * 100)
print("Turnover20 Attribution Research")
print("=" * 100)

display_columns = [
    "version",
    "valid_months",
    "mean_ic",
    "ic_std",
    "icir",
    "negative_ic_ratio",
]

print(
    summary_df[
        display_columns
    ].to_string(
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
            "negative_ic_ratio": (
                lambda value:
                f"{value:.2%}"
            ),
        },
    )
)

print("=" * 100)

print(
    "\n汇总结果已保存：",
    RESULT_SAVE_PATH,
)

print(
    "月频IC明细已保存：",
    IC_DETAIL_SAVE_PATH,
)


# ============================================================
# 24. 计算Alpha保留比例
# ============================================================

raw_ic_row = summary_df[
    summary_df["version"]
    == "Raw Turnover20"
]

incremental_ic_row = summary_df[
    summary_df["factor_column"]
    == "turnover_incremental_alpha"
]

if (
    not raw_ic_row.empty
    and not incremental_ic_row.empty
):

    raw_ic = (
        raw_ic_row.iloc[0]["mean_ic"]
    )

    incremental_ic = (
        incremental_ic_row.iloc[0]["mean_ic"]
    )

    if (
        pd.notna(raw_ic)
        and not np.isclose(raw_ic, 0)
    ):

        retention_ratio = (
            abs(incremental_ic)
            / abs(raw_ic)
        )

        print(
            "\n增量Alpha保留比例：",
            f"{retention_ratio:.2%}",
        )

        print(
            "定义："
            "|最终增量IC| / |原始IC|"
        )


# ============================================================
# 25. 研究解释提示
# ============================================================

print("\n")
print("=" * 100)
print("Interpretation Guide")
print("=" * 100)

print(
    "Raw Turnover20："
    "原始换手率因子的预测能力。"
)

print(
    "Size Neutralized："
    "去除市值暴露后的预测能力。"
)

print(
    "Industry Neutralized："
    "去除行业暴露后的预测能力。"
)

print(
    "Industry + Size Neutralized："
    "同时控制行业和市值后的预测能力。"
)

print(
    "Industry + Size + Volatility "
    "Orthogonalized："
    "控制行业、市值和波动率后，"
    "Turnover20独有的增量预测能力。"
)

print("\nTurnover20完整归因分析运行完成。")