import os
import time
import numpy as np
import pandas as pd
import tushare as ts
from scipy.stats import spearmanr


# ============================================================
# 0. 参数设置
# ============================================================

TOKEN = "74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a"

RAW_DATA_PATH = "data/hs300_raw.csv"
TURNOVER_RAW_PATH = "data/hs300_turnover_raw.csv"
FACTOR_SAVE_PATH = "factor_library/turnover20.csv"
IC_SAVE_PATH = "research_results/turnover20_monthly_ic.csv"
GROUP_SAVE_PATH = "research_results/turnover20_group_return.csv"

START_DATE = "20230101"
END_DATE = "20241231"

LOOKBACK_WINDOW = 20
FORWARD_WINDOW = 60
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
# 1. 创建目录
# ============================================================

os.makedirs("data", exist_ok=True)
os.makedirs("factor_library", exist_ok=True)
os.makedirs("research_results", exist_ok=True)


# ============================================================
# 2. 初始化 Tushare
# ============================================================

ts.set_token(TOKEN)
pro = ts.pro_api()


# ============================================================
# 3. 读取本地 HS300 行情数据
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

missing_columns = required_columns - set(df.columns)

if missing_columns:
    raise ValueError(
        f"HS300行情数据缺少字段：{missing_columns}"
    )

df["trade_date"] = (
    df["trade_date"]
    .astype(str)
    .str.replace(".0", "", regex=False)
    .str.zfill(8)
)

df["close"] = pd.to_numeric(
    df["close"],
    errors="coerce",
)

df = (
    df.sort_values(
        ["stock", "trade_date"]
    )
    .drop_duplicates(
        subset=["stock", "trade_date"],
        keep="last",
    )
    .reset_index(drop=True)
)

print("HS300原始行情数据规模：", df.shape)
print("股票数量：", df["stock"].nunique())
print(
    "行情日期范围：",
    df["trade_date"].min(),
    "至",
    df["trade_date"].max(),
)


# ============================================================
# 4. 获取或读取本地换手率数据
# ============================================================

if os.path.exists(TURNOVER_RAW_PATH):

    print(
        "\n检测到本地换手率数据，直接读取：",
        TURNOVER_RAW_PATH,
    )

    turnover_df = pd.read_csv(
        TURNOVER_RAW_PATH,
        dtype={
            "stock": str,
            "trade_date": str,
        },
    )

else:

    print("\n未检测到本地换手率数据，开始从 Tushare 下载。")

    all_turnover = []
    codes = sorted(df["stock"].dropna().unique())

    failed_codes = []

    for i, code in enumerate(codes, start=1):

        print(f"[{i}/{len(codes)}] 下载：{code}")

        try:
            tmp = pro.daily_basic(
                ts_code=code,
                start_date=START_DATE,
                end_date=END_DATE,
                fields=(
                    "ts_code,"
                    "trade_date,"
                    "turnover_rate"
                ),
            )

            if tmp is None or tmp.empty:
                print(f"无换手率数据：{code}")
                failed_codes.append(code)
                continue

            tmp["stock"] = code

            all_turnover.append(
                tmp[
                    [
                        "stock",
                        "trade_date",
                        "turnover_rate",
                    ]
                ]
            )

            # 防止请求过于密集，可按积分和接口情况调整
            time.sleep(0.05)

        except Exception as error:
            print(f"下载失败：{code}，错误：{error}")
            failed_codes.append(code)

    if not all_turnover:
        raise RuntimeError(
            "没有成功下载任何换手率数据，请检查 "
            "Tushare Token、接口权限或网络。"
        )

    turnover_df = pd.concat(
        all_turnover,
        ignore_index=True,
    )

    turnover_df.to_csv(
        TURNOVER_RAW_PATH,
        index=False,
        encoding="utf-8-sig",
    )

    print(
        "\n换手率原始数据已保存：",
        TURNOVER_RAW_PATH,
    )

    if failed_codes:
        print(
            "下载失败的股票数量：",
            len(failed_codes),
        )
        print(
            "部分失败股票：",
            failed_codes[:10],
        )


# ============================================================
# 5. 清洗换手率数据
# ============================================================

turnover_df["trade_date"] = (
    turnover_df["trade_date"]
    .astype(str)
    .str.replace(".0", "", regex=False)
    .str.zfill(8)
)

turnover_df["stock"] = (
    turnover_df["stock"]
    .astype(str)
)

turnover_df["turnover_rate"] = pd.to_numeric(
    turnover_df["turnover_rate"],
    errors="coerce",
)

turnover_df = (
    turnover_df.drop_duplicates(
        subset=["stock", "trade_date"],
        keep="last",
    )
    .sort_values(
        ["stock", "trade_date"]
    )
    .reset_index(drop=True)
)

print(
    "\n换手率数据规模：",
    turnover_df.shape,
)

print(
    "换手率股票数量：",
    turnover_df["stock"].nunique(),
)


# ============================================================
# 6. 合并行情与换手率
# ============================================================

df = df.merge(
    turnover_df[
        [
            "stock",
            "trade_date",
            "turnover_rate",
        ]
    ],
    on=[
        "stock",
        "trade_date",
    ],
    how="left",
    validate="one_to_one",
)

print("合并后数据规模：", df.shape)

turnover_missing_rate = (
    df["turnover_rate"].isna().mean()
)

print(
    "turnover_rate 缺失比例：",
    f"{turnover_missing_rate:.2%}",
)


# ============================================================
# 7. 重新排序
# ============================================================

df = (
    df.sort_values(
        ["stock", "trade_date"]
    )
    .reset_index(drop=True)
)


# ============================================================
# 8. 构造 Turnover20
# ============================================================

df["turnover20"] = (
    df.groupby("stock")["turnover_rate"]
    .transform(
        lambda series: (
            series.rolling(
                window=LOOKBACK_WINDOW,
                min_periods=LOOKBACK_WINDOW,
            )
            .mean()
        )
    )
)


# ============================================================
# 9. 构造 FutureReturn60
# ============================================================
# t日因子匹配 t+1 至 t+60 的持有期收益。
# 使用收盘价框架：close(t+60) / close(t) - 1。
# 后续更严格的可交易回测中，应改用下一交易日开盘价建仓。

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
# 10. 保存 Turnover20 到因子库
# ============================================================

factor_library_df = (
    df[
        [
            "stock",
            "trade_date",
            "turnover20",
        ]
    ]
    .drop_duplicates(
        subset=["stock", "trade_date"],
        keep="last",
    )
    .sort_values(
        ["stock", "trade_date"]
    )
)

factor_library_df.to_csv(
    FACTOR_SAVE_PATH,
    index=False,
    encoding="utf-8-sig",
)

print(
    "\nTurnover20 已保存到因子库：",
    FACTOR_SAVE_PATH,
)


# ============================================================
# 11. 构造月末截面
# ============================================================

df["month"] = df["trade_date"].str[:6]

monthly_df = (
    df.groupby(
        ["stock", "month"],
        group_keys=False,
    )
    .tail(1)
    .copy()
)

print(
    "\n月末截面数据规模：",
    monthly_df.shape,
)

print(
    "月末截面月份数量：",
    monthly_df["month"].nunique(),
)


# ============================================================
# 12. 计算月频横截面 Rank IC
# ============================================================

# ============================================================
# 12. 月频横截面 Rank IC
# ============================================================
# ============================================================
# 12. 月频横截面 Rank IC
# ============================================================

monthly_ic_records = []

ic_test_df = (
    monthly_df[
        [
            "trade_date",
            "stock",
            "turnover20",
            "future_return60",
        ]
    ]
    .dropna()
    .copy()
)

for trade_date, group in ic_test_df.groupby("trade_date"):

    if len(group) < MIN_STOCK_NUM:
        continue

    # 因子横截面完全没有差异时，IC无法计算
    if group["turnover20"].nunique() < 2:
        print(
            f"跳过 {trade_date}："
            "turnover20 横截面没有差异"
        )
        continue

    # 未来收益横截面完全没有差异时，IC无法计算
    if group["future_return60"].nunique() < 2:
        print(
            f"跳过 {trade_date}："
            "future_return60 横截面没有差异"
        )
        continue

    ic, p_value = spearmanr(
        group["turnover20"],
        group["future_return60"],
    )

    if pd.isna(ic):
        print(f"跳过 {trade_date}：IC 为 NaN")
        continue

    # append必须接收一个对象，这里追加一条字典记录
    monthly_ic_records.append(
        {
            "trade_date": trade_date,
            "stock_count": len(group),
            "ic": ic,
            "p_value": p_value,
        }
    )


# ============================================================
# 13. 汇总和保存月频 IC
# ============================================================

monthly_ic_df = pd.DataFrame(monthly_ic_records)

if monthly_ic_df.empty:
    raise RuntimeError(
        "没有生成有效的月频 IC。"
        "请检查 turnover20、future_return60 "
        "以及月末截面数据。"
    )

mean_ic = monthly_ic_df["ic"].mean()

ic_std = monthly_ic_df["ic"].std(ddof=1)

if pd.isna(ic_std) or np.isclose(ic_std, 0):
    icir = np.nan
else:
    icir = mean_ic / ic_std

monthly_ic_df.to_csv(
    IC_SAVE_PATH,
    index=False,
    encoding="utf-8-sig",
)

print("\n月频 IC 前 5 条：")
print(monthly_ic_df.head())

print("\n==============================")
print("Turnover20 Monthly IC Result")
print("==============================")

print(f"有效月份数量：{len(monthly_ic_df)}")
print(f"Mean IC       ：{mean_ic:.6f}")
print(f"IC Std        ：{ic_std:.6f}")
print(f"ICIR          ：{icir:.6f}")

negative_ic_ratio = (
    monthly_ic_df["ic"] < 0
).mean()

print(
    "IC 为负的月份比例："
    f"{negative_ic_ratio:.2%}"
)

print(
    "月频 IC 明细已保存：",
    IC_SAVE_PATH,
)


# ============================================================
# 14. 定义稳健的 Q1-Q5 分组函数
# ============================================================

def assign_quantile_group(
    factor_series,
    quantile_num=5,
):
    """
    对单个月末横截面的因子进行Q1-Q5分组。

    使用rank(method='first')处理完全相同的因子值，
    避免pd.qcut出现Bin edges must be unique报错。
    """

    result = pd.Series(
        np.nan,
        index=factor_series.index,
        dtype="object",
    )

    valid_series = factor_series.dropna()

    # 样本过少时不分组
    if len(valid_series) < MIN_STOCK_NUM:
        return result

    # 不同因子值少于分组数量时不分组
    if valid_series.nunique() < quantile_num:
        return result

    # 打破并列值，但保持整体排序方向
    ranked_series = valid_series.rank(
        method="first",
        ascending=True,
    )

    try:
        assigned_group = pd.qcut(
            ranked_series,
            q=quantile_num,
            labels=GROUP_LABELS,
        )

        result.loc[valid_series.index] = (
            assigned_group.astype(str)
        )

    except ValueError as error:
        print(
            "跳过一个无法分组的截面，错误：",
            error,
        )

    return result


# ============================================================
# 15. 构造月频 Q1-Q5 分组
# ============================================================

quantile_df = (
    monthly_df[
        [
            "trade_date",
            "stock",
            "turnover20",
            "future_return60",
        ]
    ]
    .dropna()
    .copy()
)

quantile_df["group"] = (
    quantile_df.groupby(
        "trade_date",
        group_keys=False,
    )["turnover20"]
    .apply(assign_quantile_group)
)

quantile_df = quantile_df.dropna(
    subset=["group"]
)

quantile_df["group"] = pd.Categorical(
    quantile_df["group"],
    categories=GROUP_LABELS,
    ordered=True,
)

print(
    "\n成功分层的样本数量：",
    len(quantile_df),
)

print(
    "成功分层的月份数量：",
    quantile_df["trade_date"].nunique(),
)


# ============================================================
# 16. 计算每个月每一层的等权收益
# ============================================================

monthly_group_return = (
    quantile_df.groupby(
        [
            "trade_date",
            "group",
        ],
        observed=True,
    )["future_return60"]
    .mean()
    .reset_index()
)

print("\n每月分层收益前 10 条：")
print(monthly_group_return.head(10))


# ============================================================
# 17. 计算各层跨月份平均收益
# ============================================================

group_return = (
    monthly_group_return.groupby(
        "group",
        observed=True,
    )["future_return60"]
    .mean()
    .reindex(GROUP_LABELS)
)

group_return_df = (
    group_return
    .rename("mean_future_return60")
    .reset_index()
)

group_return_df.to_csv(
    GROUP_SAVE_PATH,
    index=False,
    encoding="utf-8-sig",
)

print("\n==============================")
print("Turnover20 Q1-Q5 Group Return")
print("==============================")

for group_name, group_value in group_return.items():

    if pd.isna(group_value):
        print(f"{group_name}: NaN")
    else:
        print(
            f"{group_name}: "
            f"{group_value:.6f} "
            f"({group_value:.2%})"
        )

print(
    "\n分层回测结果已保存：",
    GROUP_SAVE_PATH,
)


# ============================================================
# 18. 计算 Long-Short
# ============================================================
# 当前Mean IC为负，因此理论方向是：
# 做多低换手率Q1，做空高换手率Q5。

if (
    pd.notna(group_return.loc["Q1"])
    and pd.notna(group_return.loc["Q5"])
):

    long_short = (
        group_return.loc["Q1"]
        - group_return.loc["Q5"]
    )

    print(
        "\nLong-Short（Q1 - Q5）：",
        f"{long_short:.6f}",
        f"({long_short:.2%})",
    )

else:

    long_short = np.nan

    print(
        "\n无法计算 Long-Short："
        "Q1或Q5缺少有效收益。"
    )


# ============================================================
# 19. 检查分层单调性
# ============================================================

valid_group_return = group_return.dropna()

if len(valid_group_return) == QUANTILE_NUM:

    # 负IC因子理想状态：Q1 > Q2 > Q3 > Q4 > Q5
    is_monotonic_decreasing = all(
        valid_group_return.iloc[i]
        >= valid_group_return.iloc[i + 1]
        for i in range(
            len(valid_group_return) - 1
        )
    )

    print(
        "Q1至Q5是否严格单调下降：",
        is_monotonic_decreasing,
    )

else:

    print(
        "有效分组不足5层，"
        "无法进行完整单调性检查。"
    )


# ============================================================
# 20. 研究结论提示
# ============================================================

print("\n==============================")
print("Research Interpretation")
print("==============================")

if mean_ic < 0:

    print(
        "Turnover20 的 Mean IC 为负，说明过去20日"
        "平均换手率越高，未来60日收益倾向越低。"
    )

    print(
        "理论交易方向：做多低换手率组Q1，"
        "做空高换手率组Q5。"
    )

else:

    print(
        "Turnover20 的 Mean IC 为正，说明过去20日"
        "平均换手率越高，未来60日收益倾向越高。"
    )

    print(
        "理论交易方向：做多高换手率组Q5，"
        "做空低换手率组Q1。"
    )

print("\nTurnover20 因子研究运行完成。")