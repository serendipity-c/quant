from pathlib import Path

import numpy as np
import pandas as pd


# ============================================================
# 0. 因子定义与研究配置
# ============================================================
# 因子库名称：Volume_Return_Rank_Divergence_20D
#
# Factor(t) = RANK(TS_MEAN(volume, 20))
#             - RANK(TS_PCTCHANGE(close, 20))
#
# RANK 是当日真实 HS300 成分股横截面排名（百分位）。
# 因子值越高：近 20 日成交量较高、价格表现相对较弱。

BASE_DIR = Path("data/hs300_2015_2024")
ALL_DAILY_PATH = BASE_DIR / "hs300_daily_all_stocks.csv"
MEMBERSHIP_PATH = BASE_DIR / "hs300_membership_daily.csv"

FACTOR_NAME = "volume_return_rank_divergence_20d"
LOOKBACK_WINDOW = 20
FORWARD_WINDOW = 20
QUANTILE_NUM = 5
MIN_STOCK_NUM = 30

FACTOR_SAVE_PATH = (
    Path("factor_library")
    / "volume_return_rank_divergence_20d_10y.csv"
)
PANEL_SAVE_PATH = (
    Path("research_results")
    / "volume_return_rank_divergence_20d_10y_dynamic_panel.csv"
)
SUMMARY_SAVE_PATH = (
    Path("research_results")
    / "volume_return_rank_divergence_20d_10y_summary.csv"
)
IC_DETAIL_SAVE_PATH = (
    Path("research_results")
    / "volume_return_rank_divergence_20d_10y_ic_detail.csv"
)
GROUP_RETURN_SAVE_PATH = (
    Path("research_results")
    / "volume_return_rank_divergence_20d_10y_group_return.csv"
)

SAMPLE_PERIODS = {
    "full_2015_2024": ("20150101", "20241231"),
    "development_2015_2019": ("20150101", "20191231"),
    "validation_2020_2022": ("20200101", "20221231"),
    "test_2023_2024": ("20230101", "20241231"),
}


# ============================================================
# 1. 通用函数
# ============================================================

def clean_date_series(series):
    return (
        series.astype(str)
        .str.replace(".0", "", regex=False)
        .str.zfill(8)
    )


def safe_numeric(dataframe, columns):
    for column in columns:
        if column in dataframe.columns:
            dataframe[column] = pd.to_numeric(
                dataframe[column],
                errors="coerce",
            )
    return dataframe


def calculate_rank_ic(
    dataframe,
    factor_name,
    label_name,
    sample_name,
    overlap_type,
    selected_dates=None,
    start_date=None,
    end_date=None,
):
    test_df = dataframe.copy()

    if start_date is not None:
        test_df = test_df[test_df["trade_date"] >= start_date]
    if end_date is not None:
        test_df = test_df[test_df["trade_date"] <= end_date]
    if selected_dates is not None:
        test_df = test_df[test_df["trade_date"].isin(selected_dates)]

    test_df = test_df[
        ["trade_date", "stock", factor_name, label_name]
    ].dropna()

    records = []
    for trade_date, group in test_df.groupby("trade_date"):
        if len(group) < MIN_STOCK_NUM:
            continue
        if group[factor_name].nunique() < 2:
            continue
        if group[label_name].nunique() < 2:
            continue

        # Spearman Rank IC = 两个变量分别取秩后计算 Pearson 相关。
        # 这样不依赖 scipy，脚本可直接在当前项目环境运行。
        factor_rank = group[factor_name].rank(method="average")
        label_rank = group[label_name].rank(method="average")
        ic = factor_rank.corr(label_rank, method="pearson")
        if pd.isna(ic):
            continue

        records.append(
            {
                "sample_name": sample_name,
                "overlap_type": overlap_type,
                "trade_date": trade_date,
                "factor_name": factor_name,
                "label_name": label_name,
                "stock_count": len(group),
                "ic": ic,
            }
        )

    detail_df = pd.DataFrame(records)
    if detail_df.empty:
        return (
            {
                "sample_name": sample_name,
                "overlap_type": overlap_type,
                "factor_name": factor_name,
                "label_name": label_name,
                "valid_periods": 0,
                "mean_ic": np.nan,
                "ic_std": np.nan,
                "icir": np.nan,
                "positive_ic_ratio": np.nan,
            },
            detail_df,
        )

    mean_ic = detail_df["ic"].mean()
    ic_std = detail_df["ic"].std(ddof=1)
    icir = np.nan if np.isclose(ic_std, 0) else mean_ic / ic_std

    return (
        {
            "sample_name": sample_name,
            "overlap_type": overlap_type,
            "factor_name": factor_name,
            "label_name": label_name,
            "valid_periods": len(detail_df),
            "mean_ic": mean_ic,
            "ic_std": ic_std,
            "icir": icir,
            "positive_ic_ratio": (detail_df["ic"] > 0).mean(),
        },
        detail_df,
    )


def calculate_month_end_group_returns(dataframe, factor_name, label_name):
    """月末等权五分组，避免 20 日标签的日频重叠。"""
    month_end_df = dataframe.copy()
    month_end_df["month"] = month_end_df["trade_date"].str[:6]
    month_end_df = (
        month_end_df.groupby(["stock", "month"], group_keys=False)
        .tail(1)
        [["trade_date", "stock", factor_name, label_name]]
        .dropna()
        .copy()
    )

    records = []
    for trade_date, group in month_end_df.groupby("trade_date"):
        group = group.copy()
        if len(group) < MIN_STOCK_NUM:
            continue
        if group[factor_name].nunique() < QUANTILE_NUM:
            continue

        group["quantile"] = pd.qcut(
            group[factor_name],
            q=QUANTILE_NUM,
            labels=False,
            duplicates="drop",
        ) + 1

        group_return = group.groupby("quantile")[label_name].mean()
        if len(group_return) != QUANTILE_NUM:
            continue

        record = {
            "trade_date": trade_date,
            "stock_count": len(group),
            "q1_return": group_return.loc[1],
            "q2_return": group_return.loc[2],
            "q3_return": group_return.loc[3],
            "q4_return": group_return.loc[4],
            "q5_return": group_return.loc[5],
            "long_short_q5_minus_q1": (
                group_return.loc[5] - group_return.loc[1]
            ),
        }
        records.append(record)

    return pd.DataFrame(records)


# ============================================================
# 2. 读取并清洗十年完整历史行情
# ============================================================

Path("factor_library").mkdir(parents=True, exist_ok=True)
Path("research_results").mkdir(parents=True, exist_ok=True)

if not ALL_DAILY_PATH.exists():
    raise FileNotFoundError(f"找不到历史行情文件：{ALL_DAILY_PATH}")
if not MEMBERSHIP_PATH.exists():
    raise FileNotFoundError(f"找不到动态成员文件：{MEMBERSHIP_PATH}")

daily_df = pd.read_csv(
    ALL_DAILY_PATH,
    dtype={"stock": str, "ts_code": str, "trade_date": str},
)

required_daily_columns = {"stock", "trade_date", "open", "close", "vol"}
missing_columns = required_daily_columns - set(daily_df.columns)
if missing_columns:
    raise ValueError(f"历史行情缺少字段：{missing_columns}")

daily_df["stock"] = daily_df["stock"].astype(str)
daily_df["trade_date"] = clean_date_series(daily_df["trade_date"])
daily_df = safe_numeric(
    daily_df,
    ["open", "high", "low", "close", "pre_close", "pct_chg", "vol", "amount"],
)
daily_df = (
    daily_df.dropna(subset=["stock", "trade_date", "open", "close", "vol"])
    .drop_duplicates(subset=["stock", "trade_date"], keep="last")
    .sort_values(["stock", "trade_date"])
    .reset_index(drop=True)
)

print("=" * 100)
print("Volume Return Rank Divergence 20D: 10-Year PIT Replication")
print("=" * 100)
print("历史行情规模：", daily_df.shape)
print("股票数量：", daily_df["stock"].nunique())
print("行情范围：", daily_df["trade_date"].min(), "至", daily_df["trade_date"].max())


# ============================================================
# 3. 在完整股票历史上构造时序因子和可交易标签
# ============================================================
# 时序计算必须在完整历史上进行；不能先过滤 HS300，
# 否则成分变更时会人为截断 20 日滚动窗口。

stock_group = daily_df.groupby("stock", group_keys=False)
daily_df["daily_return"] = stock_group["close"].pct_change(fill_method=None)
daily_df["volume_mean_20"] = stock_group["vol"].transform(
    lambda series: series.rolling(
        window=LOOKBACK_WINDOW,
        min_periods=LOOKBACK_WINDOW,
    ).mean()
)
daily_df["close_return_20"] = stock_group["close"].transform(
    lambda series: series.pct_change(
        periods=LOOKBACK_WINDOW,
        fill_method=None,
    )
)

# 因子于 t 日收盘后完整形成，因此采用 t+1 开盘建仓。
daily_df["next_open"] = stock_group["open"].shift(-1)
daily_df["exit_open"] = stock_group["open"].shift(-(FORWARD_WINDOW + 1))
daily_df["future_open_to_open_20"] = (
    daily_df["exit_open"] / daily_df["next_open"] - 1
)


# ============================================================
# 4. 读取动态 HS300 股票池，并在 PIT 截面内计算 RANK
# ============================================================

membership_df = pd.read_csv(
    MEMBERSHIP_PATH,
    dtype={"stock": str, "trade_date": str, "snapshot_date": str},
)
membership_df["stock"] = membership_df["stock"].astype(str)
membership_df["trade_date"] = clean_date_series(membership_df["trade_date"])
membership_df = (
    membership_df.drop_duplicates(subset=["stock", "trade_date"], keep="last")
    .sort_values(["trade_date", "stock"])
    .reset_index(drop=True)
)

research_columns = [
    "stock",
    "trade_date",
    "daily_return",
    "volume_mean_20",
    "close_return_20",
    "future_open_to_open_20",
]
research_df = membership_df.merge(
    daily_df[research_columns],
    on=["stock", "trade_date"],
    how="inner",
    validate="one_to_one",
)
research_df = research_df.dropna(
    subset=["volume_mean_20", "close_return_20"]
).copy()

# 这里的两个 rank 只使用当日真实 HS300 成分股。
research_df["volume_mean_20_rank"] = research_df.groupby("trade_date")[
    "volume_mean_20"
].rank(method="average", pct=True)
research_df["close_return_20_rank"] = research_df.groupby("trade_date")[
    "close_return_20"
].rank(method="average", pct=True)
research_df[FACTOR_NAME] = (
    research_df["volume_mean_20_rank"]
    - research_df["close_return_20_rank"]
)
research_df = research_df.sort_values(["trade_date", "stock"]).reset_index(drop=True)

factor_save_df = research_df[
    [
        "stock",
        "trade_date",
        "volume_mean_20",
        "close_return_20",
        "volume_mean_20_rank",
        "close_return_20_rank",
        FACTOR_NAME,
    ]
]
factor_save_df.to_csv(FACTOR_SAVE_PATH, index=False, encoding="utf-8-sig")
research_df.to_csv(PANEL_SAVE_PATH, index=False, encoding="utf-8-sig")

print("\n动态 HS300 研究面板规模：", research_df.shape)
print("因子文件已保存：", FACTOR_SAVE_PATH)
print("研究面板已保存：", PANEL_SAVE_PATH)


# ============================================================
# 5. 日频与非重叠 IC 检验
# ============================================================

all_trade_dates = sorted(research_df["trade_date"].unique())
non_overlap_dates = set(all_trade_dates[::FORWARD_WINDOW])
summary_records = []
all_ic_details = []

for sample_name, (start_date, end_date) in SAMPLE_PERIODS.items():
    for overlap_type, selected_dates in [
        ("daily_observation", None),
        ("non_overlap_20d", non_overlap_dates),
    ]:
        summary, detail = calculate_rank_ic(
            dataframe=research_df,
            factor_name=FACTOR_NAME,
            label_name="future_open_to_open_20",
            sample_name=sample_name,
            overlap_type=overlap_type,
            selected_dates=selected_dates,
            start_date=start_date,
            end_date=end_date,
        )
        summary_records.append(summary)
        if not detail.empty:
            all_ic_details.append(detail)

summary_df = pd.DataFrame(summary_records)
summary_df.to_csv(SUMMARY_SAVE_PATH, index=False, encoding="utf-8-sig")

if all_ic_details:
    pd.concat(all_ic_details, ignore_index=True).to_csv(
        IC_DETAIL_SAVE_PATH,
        index=False,
        encoding="utf-8-sig",
    )


# ============================================================
# 6. 月末五分组与多空收益
# ============================================================

group_return_df = calculate_month_end_group_returns(
    dataframe=research_df,
    factor_name=FACTOR_NAME,
    label_name="future_open_to_open_20",
)
group_return_df.to_csv(
    GROUP_RETURN_SAVE_PATH,
    index=False,
    encoding="utf-8-sig",
)

print("\n" + "=" * 100)
print("Rank IC Summary")
print("=" * 100)
print(
    summary_df.to_string(
        index=False,
        formatters={
            "mean_ic": lambda value: f"{value:.6f}",
            "ic_std": lambda value: f"{value:.6f}",
            "icir": lambda value: f"{value:.6f}",
            "positive_ic_ratio": lambda value: f"{value:.2%}",
        },
    )
)

print("\n" + "=" * 100)
print("Month-End Quantile Portfolio Summary")
print("=" * 100)
if group_return_df.empty:
    print("没有足够样本形成完整五分组。")
else:
    group_summary = group_return_df.drop(columns=["trade_date", "stock_count"]).mean()
    print(group_summary.to_frame("mean_future_open_to_open_20").to_string())
    print("有效月末截面数：", len(group_return_df))

print("\n结果文件：")
print("-", SUMMARY_SAVE_PATH)
print("-", IC_DETAIL_SAVE_PATH)
print("-", GROUP_RETURN_SAVE_PATH)
