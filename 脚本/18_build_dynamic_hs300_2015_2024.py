import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import tushare as ts


# ============================================================
# 0. 参数设置
# ============================================================

INDEX_CODE = "000300.SH"

START_DATE = "20150101"
END_DATE = "20241231"

# 为2015年初寻找此前最近的成分股快照
SNAPSHOT_START_DATE = "20141201"

BASE_DIR = Path(
    "data/hs300_2015_2024"
)

DAILY_STOCK_DIR = (
    BASE_DIR / "daily_by_stock"
)

SNAPSHOT_PATH = (
    BASE_DIR
    / "hs300_weight_snapshots.csv"
)

STOCK_UNION_PATH = (
    BASE_DIR
    / "hs300_stock_union.csv"
)

ALL_DAILY_PATH = (
    BASE_DIR
    / "hs300_daily_all_stocks.csv"
)

TRADE_CALENDAR_PATH = (
    BASE_DIR
    / "trade_calendar_2015_2024.csv"
)

MEMBERSHIP_PATH = (
    BASE_DIR
    / "hs300_membership_daily.csv"
)

DYNAMIC_PANEL_PATH = (
    BASE_DIR
    / "hs300_dynamic_panel_2015_2024.csv"
)

FAILED_WEIGHT_PATH = (
    BASE_DIR
    / "failed_weight_queries.csv"
)

FAILED_DAILY_PATH = (
    BASE_DIR
    / "failed_daily_codes.csv"
)

API_SLEEP_SECONDS = 0.12

# 正常运行保持False
FORCE_REFRESH_SNAPSHOTS = False
FORCE_REFRESH_DAILY = False
FORCE_REFRESH_MEMBERSHIP = False


# ============================================================
# 1. 创建目录
# ============================================================

BASE_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

DAILY_STOCK_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


# ============================================================
# 2. 初始化Tushare
# ============================================================



ts.set_token("74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a")

pro = ts.pro_api()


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


def convert_numeric(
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
# 4. 生成按月查询区间
# ============================================================

def generate_month_ranges(
    start_date,
    end_date,
):

    start_timestamp = pd.Timestamp(
        start_date
    )

    end_timestamp = pd.Timestamp(
        end_date
    )

    month_starts = pd.date_range(
        start=start_timestamp.replace(
            day=1
        ),
        end=end_timestamp,
        freq="MS",
    )

    ranges = []

    for month_start in month_starts:

        month_end = (
            month_start
            + pd.offsets.MonthEnd(0)
        )

        query_start = max(
            month_start,
            start_timestamp,
        )

        query_end = min(
            month_end,
            end_timestamp,
        )

        ranges.append(
            (
                query_start.strftime(
                    "%Y%m%d"
                ),
                query_end.strftime(
                    "%Y%m%d"
                ),
            )
        )

    return ranges


# ============================================================
# 5. 下载历史沪深300权重快照
# ============================================================

def download_weight_snapshots():

    if (
        SNAPSHOT_PATH.exists()
        and not FORCE_REFRESH_SNAPSHOTS
    ):

        print(
            "\n检测到本地权重快照：",
            SNAPSHOT_PATH,
        )

        snapshot_df = pd.read_csv(
            SNAPSHOT_PATH,
            dtype={
                "index_code": str,
                "con_code": str,
                "trade_date": str,
            },
        )

        snapshot_df["trade_date"] = (
            clean_date_series(
                snapshot_df["trade_date"]
            )
        )

        return snapshot_df

    print(
        "\n开始下载沪深300历史成分权重快照。"
    )

    month_ranges = generate_month_ranges(
        SNAPSHOT_START_DATE,
        END_DATE,
    )

    snapshot_list = []
    failed_queries = []

    for number, (
        query_start,
        query_end,
    ) in enumerate(
        month_ranges,
        start=1,
    ):

        print(
            f"[{number}/{len(month_ranges)}] "
            f"index_weight："
            f"{query_start} - {query_end}"
        )

        try:

            tmp = pro.index_weight(
                index_code=INDEX_CODE,
                start_date=query_start,
                end_date=query_end,
            )

            if (
                tmp is None
                or tmp.empty
            ):

                print(
                    "该查询区间未返回数据。"
                )

                failed_queries.append(
                    {
                        "start_date":
                            query_start,
                        "end_date":
                            query_end,
                        "error":
                            "empty result",
                    }
                )

                continue

            required_columns = {
                "index_code",
                "con_code",
                "trade_date",
                "weight",
            }

            missing_columns = (
                required_columns
                - set(tmp.columns)
            )

            if missing_columns:

                failed_queries.append(
                    {
                        "start_date":
                            query_start,
                        "end_date":
                            query_end,
                        "error":
                            (
                                "missing columns: "
                                + str(
                                    missing_columns
                                )
                            ),
                    }
                )

                continue

            snapshot_list.append(
                tmp[
                    [
                        "index_code",
                        "con_code",
                        "trade_date",
                        "weight",
                    ]
                ]
            )

            time.sleep(
                API_SLEEP_SECONDS
            )

        except Exception as error:

            print(
                "查询失败：",
                error,
            )

            failed_queries.append(
                {
                    "start_date":
                        query_start,
                    "end_date":
                        query_end,
                    "error":
                        str(error),
                }
            )

    if failed_queries:

        pd.DataFrame(
            failed_queries
        ).to_csv(
            FAILED_WEIGHT_PATH,
            index=False,
            encoding="utf-8-sig",
        )

    if not snapshot_list:

        raise RuntimeError(
            "index_weight没有返回任何历史成分股数据。\n"
            "无法构造真实动态沪深300股票池。\n\n"
            "请检查：\n"
            "1. Tushare Token是否有效\n"
            "2. index_weight接口权限\n"
            "3. 终端打印的接口错误\n"
            f"失败日志：{FAILED_WEIGHT_PATH}"
        )

    snapshot_df = pd.concat(
        snapshot_list,
        ignore_index=True,
    )

    snapshot_df["trade_date"] = (
        clean_date_series(
            snapshot_df["trade_date"]
        )
    )

    snapshot_df["con_code"] = (
        snapshot_df["con_code"]
        .astype(str)
    )

    snapshot_df["weight"] = (
        pd.to_numeric(
            snapshot_df["weight"],
            errors="coerce",
        )
    )

    snapshot_df = (
        snapshot_df
        .dropna(
            subset=[
                "trade_date",
                "con_code",
            ]
        )
        .drop_duplicates(
            subset=[
                "trade_date",
                "con_code",
            ],
            keep="last",
        )
        .sort_values(
            [
                "trade_date",
                "con_code",
            ]
        )
        .reset_index(drop=True)
    )

    snapshot_df.to_csv(
        SNAPSHOT_PATH,
        index=False,
        encoding="utf-8-sig",
    )

    print(
        "\n历史权重快照已保存：",
        SNAPSHOT_PATH,
    )

    return snapshot_df


# ============================================================
# 6. 权重快照质量检查
# ============================================================

def check_weight_snapshots(
    snapshot_df,
):

    snapshot_count = (
        snapshot_df.groupby(
            "trade_date"
        )["con_code"]
        .nunique()
    )

    print("\n" + "=" * 80)
    print("HS300 Weight Snapshot Check")
    print("=" * 80)

    print(
        "快照记录数：",
        len(snapshot_df),
    )

    print(
        "快照日期数量：",
        snapshot_df[
            "trade_date"
        ].nunique(),
    )

    print(
        "快照日期范围：",
        snapshot_df[
            "trade_date"
        ].min(),
        "至",
        snapshot_df[
            "trade_date"
        ].max(),
    )

    print(
        "每个快照平均股票数量：",
        snapshot_count.mean(),
    )

    print(
        "最少股票数量：",
        snapshot_count.min(),
    )

    print(
        "最多股票数量：",
        snapshot_count.max(),
    )

    print(
        "历史股票并集数量：",
        snapshot_df[
            "con_code"
        ].nunique(),
    )

    print("=" * 80)

    if (
        snapshot_df[
            "trade_date"
        ].nunique()
        < 10
    ):

        raise RuntimeError(
            "历史权重快照日期过少，"
            "无法可靠构造十年动态股票池。"
        )

    if (
        snapshot_df[
            "con_code"
        ].nunique()
        <= 300
    ):

        print(
            "\n警告：历史股票并集不超过300只。"
        )

        print(
            "这可能意味着接口只返回了"
            "当前成分股，而没有完整历史成分。"
        )


# ============================================================
# 7. 保存历史成分股并集
# ============================================================

def build_stock_union(
    snapshot_df,
):

    stock_union_df = (
        snapshot_df[
            [
                "con_code",
            ]
        ]
        .rename(
            columns={
                "con_code": "stock",
            }
        )
        .dropna()
        .drop_duplicates()
        .sort_values("stock")
        .reset_index(drop=True)
    )

    stock_union_df.to_csv(
        STOCK_UNION_PATH,
        index=False,
        encoding="utf-8-sig",
    )

    print(
        "\n历史成分股并集已保存：",
        STOCK_UNION_PATH,
    )

    print(
        "历史成分股并集数量：",
        len(stock_union_df),
    )

    return (
        stock_union_df[
            "stock"
        ]
        .astype(str)
        .tolist()
    )


# ============================================================
# 8. 下载单只股票行情
# ============================================================

def download_one_stock(
    stock,
):

    stock_path = (
        DAILY_STOCK_DIR
        / f"{stock}.csv"
    )

    # 已有本地缓存则直接读取
    if (
        stock_path.exists()
        and not FORCE_REFRESH_DAILY
    ):

        local_df = pd.read_csv(
            stock_path,
            dtype={
                "stock": str,
                "ts_code": str,
                "trade_date": str,
            },
        )

        if (
            not local_df.empty
            and "trade_date"
            in local_df.columns
        ):

            local_df["trade_date"] = (
                clean_date_series(
                    local_df["trade_date"]
                )
            )

            return local_df

    daily_df = pro.daily(
        ts_code=stock,
        start_date=START_DATE,
        end_date=END_DATE,
    )

    if (
        daily_df is None
        or daily_df.empty
    ):

        return pd.DataFrame()

    daily_df["stock"] = stock

    daily_df["trade_date"] = (
        clean_date_series(
            daily_df["trade_date"]
        )
    )

    numeric_columns = [
        "open",
        "high",
        "low",
        "close",
        "pre_close",
        "change",
        "pct_chg",
        "vol",
        "amount",
    ]

    daily_df = convert_numeric(
        daily_df,
        numeric_columns,
    )

    daily_df = (
        daily_df
        .sort_values(
            "trade_date"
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

    daily_df.to_csv(
        stock_path,
        index=False,
        encoding="utf-8-sig",
    )

    return daily_df


# ============================================================
# 9. 下载全部历史股票行情
# ============================================================

def download_all_stocks(
    stock_codes,
):

    all_daily_list = []
    failed_codes = []

    print(
        "\n开始下载历史成分股日行情。"
    )

    total_stock_num = len(
        stock_codes
    )

    for number, stock in enumerate(
        stock_codes,
        start=1,
    ):

        print(
            f"[{number}/{total_stock_num}] "
            f"{stock}"
        )

        try:

            tmp = download_one_stock(
                stock
            )

            if (
                tmp is None
                or tmp.empty
            ):

                print(
                    "无有效行情：",
                    stock,
                )

                failed_codes.append(
                    {
                        "stock": stock,
                        "error": "empty data",
                    }
                )

                continue

            required_columns = {
                "stock",
                "trade_date",
                "close",
            }

            missing_columns = (
                required_columns
                - set(tmp.columns)
            )

            if missing_columns:

                print(
                    stock,
                    "缺少字段：",
                    missing_columns,
                )

                failed_codes.append(
                    {
                        "stock": stock,
                        "error": (
                            "missing columns: "
                            + str(
                                missing_columns
                            )
                        ),
                    }
                )

                continue

            all_daily_list.append(
                tmp
            )

            time.sleep(
                API_SLEEP_SECONDS
            )

        except Exception as error:

            print(
                "下载失败：",
                stock,
                error,
            )

            failed_codes.append(
                {
                    "stock": stock,
                    "error": str(error),
                }
            )

    # 保存失败股票
    if failed_codes:

        failed_df = pd.DataFrame(
            failed_codes
        )

        failed_df.to_csv(
            FAILED_DAILY_PATH,
            index=False,
            encoding="utf-8-sig",
        )

        print(
            "\n失败股票数量：",
            len(failed_codes),
        )

        print(
            "失败股票已保存：",
            FAILED_DAILY_PATH,
        )

    if not all_daily_list:

        raise RuntimeError(
            "没有成功获取任何股票行情。"
        )

    # 这里是你原代码报错的位置
    all_daily_df = pd.concat(
        all_daily_list,
        ignore_index=True,
    )

    all_daily_df["stock"] = (
        all_daily_df["stock"]
        .astype(str)
    )

    all_daily_df["trade_date"] = (
        clean_date_series(
            all_daily_df[
                "trade_date"
            ]
        )
    )

    numeric_columns = [
        "open",
        "high",
        "low",
        "close",
        "pre_close",
        "change",
        "pct_chg",
        "vol",
        "amount",
    ]

    all_daily_df = convert_numeric(
        all_daily_df,
        numeric_columns,
    )

    all_daily_df = (
        all_daily_df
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
        .reset_index(
            drop=True
        )
    )

    all_daily_df.to_csv(
        ALL_DAILY_PATH,
        index=False,
        encoding="utf-8-sig",
    )

    print(
        "\n所有历史行情已保存：",
        ALL_DAILY_PATH,
    )

    print(
        "历史行情规模：",
        all_daily_df.shape,
    )

    print(
        "实际获得行情的股票数量：",
        all_daily_df[
            "stock"
        ].nunique(),
    )

    print(
        "行情日期范围：",
        all_daily_df[
            "trade_date"
        ].min(),
        "至",
        all_daily_df[
            "trade_date"
        ].max(),
    )

    return all_daily_df


# ============================================================
# 10. 从股票行情生成交易日历
# ============================================================

def build_trade_calendar(
    all_daily_df,
):

    if (
        all_daily_df is None
        or all_daily_df.empty
    ):

        raise RuntimeError(
            "股票行情为空，"
            "无法生成交易日历。"
        )

    if (
        "trade_date"
        not in all_daily_df.columns
    ):

        raise ValueError(
            "股票行情缺少trade_date字段。"
        )

    trade_dates = (
        all_daily_df[
            "trade_date"
        ]
        .dropna()
        .astype(str)
        .drop_duplicates()
        .sort_values()
        .tolist()
    )

    trade_dates = [
        trade_date
        for trade_date in trade_dates
        if (
            START_DATE
            <= trade_date
            <= END_DATE
        )
    ]

    if not trade_dates:

        raise RuntimeError(
            "无法从股票行情中提取"
            "2015-2024交易日期。"
        )

    calendar_df = pd.DataFrame(
        {
            "trade_date":
                trade_dates
        }
    )

    calendar_df.to_csv(
        TRADE_CALENDAR_PATH,
        index=False,
        encoding="utf-8-sig",
    )

    print(
        "\n交易日历已保存：",
        TRADE_CALENDAR_PATH,
    )

    print(
        "交易日数量：",
        len(trade_dates),
    )

    print(
        "交易日期范围：",
        trade_dates[0],
        "至",
        trade_dates[-1],
    )

    return trade_dates


# ============================================================
# 11. 将权重快照扩展为每日动态股票池
# ============================================================

def build_daily_membership(
    snapshot_df,
    trade_dates,
):

    if (
        MEMBERSHIP_PATH.exists()
        and not FORCE_REFRESH_MEMBERSHIP
    ):

        print(
            "\n检测到本地动态股票池：",
            MEMBERSHIP_PATH,
        )

        membership_df = pd.read_csv(
            MEMBERSHIP_PATH,
            dtype={
                "trade_date": str,
                "stock": str,
                "snapshot_date": str,
            },
        )

        membership_df[
            "trade_date"
        ] = clean_date_series(
            membership_df[
                "trade_date"
            ]
        )

        membership_df[
            "snapshot_date"
        ] = clean_date_series(
            membership_df[
                "snapshot_date"
            ]
        )

        return membership_df

    snapshot_df = (
        snapshot_df.copy()
    )

    snapshot_df[
        "trade_date"
    ] = clean_date_series(
        snapshot_df[
            "trade_date"
        ]
    )

    snapshot_df[
        "con_code"
    ] = (
        snapshot_df[
            "con_code"
        ]
        .astype(str)
    )

    snapshot_dates = (
        snapshot_df[
            "trade_date"
        ]
        .drop_duplicates()
        .sort_values()
        .tolist()
    )

    if not snapshot_dates:

        raise RuntimeError(
            "历史权重快照日期为空。"
        )

    snapshot_date_array = (
        np.array(
            snapshot_dates,
            dtype=str,
        )
    )

    snapshot_groups = {
        snapshot_date:
            group.copy()
        for snapshot_date, group
        in snapshot_df.groupby(
            "trade_date"
        )
    }

    membership_list = []
    skipped_dates = []

    print(
        "\n开始构造每日动态沪深300股票池。"
    )

    for number, trade_date in enumerate(
        trade_dates,
        start=1,
    ):

        # 找到最近一个不晚于当前交易日的快照
        position = np.searchsorted(
            snapshot_date_array,
            trade_date,
            side="right",
        ) - 1

        if position < 0:

            skipped_dates.append(
                trade_date
            )

            continue

        snapshot_date = (
            snapshot_date_array[
                position
            ]
        )

        current_members = (
            snapshot_groups[
                snapshot_date
            ][
                [
                    "con_code",
                    "weight",
                ]
            ]
            .copy()
            .rename(
                columns={
                    "con_code":
                        "stock",
                    "weight":
                        "index_weight",
                }
            )
        )

        current_members[
            "trade_date"
        ] = trade_date

        current_members[
            "snapshot_date"
        ] = snapshot_date

        current_members[
            "is_hs300_member"
        ] = 1

        membership_list.append(
            current_members
        )

        if (
            number % 250 == 0
            or number
            == len(trade_dates)
        ):

            print(
                f"已处理交易日："
                f"{number}/"
                f"{len(trade_dates)}"
            )

    if not membership_list:

        raise RuntimeError(
            "未生成动态成分股数据。"
        )

    membership_df = pd.concat(
        membership_list,
        ignore_index=True,
    )

    membership_df[
        "index_weight"
    ] = pd.to_numeric(
        membership_df[
            "index_weight"
        ],
        errors="coerce",
    )

    membership_df = (
        membership_df[
            [
                "trade_date",
                "stock",
                "is_hs300_member",
                "index_weight",
                "snapshot_date",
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
                "trade_date",
                "stock",
            ]
        )
        .reset_index(
            drop=True
        )
    )

    membership_df.to_csv(
        MEMBERSHIP_PATH,
        index=False,
        encoding="utf-8-sig",
    )

    print(
        "\n动态股票池已保存：",
        MEMBERSHIP_PATH,
    )

    print(
        "动态股票池记录数：",
        len(membership_df),
    )

    print(
        "动态股票池日期数量：",
        membership_df[
            "trade_date"
        ].nunique(),
    )

    if skipped_dates:

        skipped_path = (
            BASE_DIR
            / "skipped_membership_dates.csv"
        )

        pd.DataFrame(
            {
                "trade_date":
                    skipped_dates
            }
        ).to_csv(
            skipped_path,
            index=False,
            encoding="utf-8-sig",
        )

        print(
            "因缺少此前快照而跳过的"
            "初期交易日数量：",
            len(skipped_dates),
        )

        print(
            "跳过日期已保存：",
            skipped_path,
        )

    return membership_df


# ============================================================
# 12. 合并动态股票池与行情
# ============================================================

def build_dynamic_panel(
    membership_df,
    all_daily_df,
):

    membership_df = (
        membership_df.copy()
    )

    all_daily_df = (
        all_daily_df.copy()
    )

    membership_df[
        "trade_date"
    ] = clean_date_series(
        membership_df[
            "trade_date"
        ]
    )

    all_daily_df[
        "trade_date"
    ] = clean_date_series(
        all_daily_df[
            "trade_date"
        ]
    )

    membership_df[
        "stock"
    ] = (
        membership_df[
            "stock"
        ]
        .astype(str)
    )

    all_daily_df[
        "stock"
    ] = (
        all_daily_df[
            "stock"
        ]
        .astype(str)
    )

    panel_df = membership_df.merge(
        all_daily_df,
        on=[
            "stock",
            "trade_date",
        ],
        how="left",
        validate="one_to_one",
    )

    missing_close_ratio = (
        panel_df[
            "close"
        ]
        .isna()
        .mean()
    )

    print(
        "\n合并后面板规模：",
        panel_df.shape,
    )

    print(
        "收盘价缺失比例：",
        f"{missing_close_ratio:.2%}",
    )

    # 停牌日没有行情很常见
    # 当前研究面板仅保留有有效收盘价的记录
    valid_panel_df = (
        panel_df
        .dropna(
            subset=[
                "close",
            ]
        )
        .sort_values(
            [
                "trade_date",
                "stock",
            ]
        )
        .reset_index(
            drop=True
        )
    )

    valid_panel_df.to_csv(
        DYNAMIC_PANEL_PATH,
        index=False,
        encoding="utf-8-sig",
    )

    print(
        "\n最终动态研究面板已保存：",
        DYNAMIC_PANEL_PATH,
    )

    print(
        "最终有效面板规模：",
        valid_panel_df.shape,
    )

    return valid_panel_df


# ============================================================
# 13. 最终质量检查
# ============================================================

def quality_check(
    snapshot_df,
    membership_df,
    panel_df,
):

    print(
        "\n"
        + "=" * 80
    )

    print(
        "Dynamic HS300 Quality Check"
    )

    print(
        "=" * 80
    )

    print(
        "历史权重快照日期数：",
        snapshot_df[
            "trade_date"
        ].nunique(),
    )

    print(
        "历史成分股并集数量：",
        snapshot_df[
            "con_code"
        ].nunique(),
    )

    membership_count = (
        membership_df.groupby(
            "trade_date"
        )["stock"]
        .nunique()
    )

    panel_count = (
        panel_df.groupby(
            "trade_date"
        )["stock"]
        .nunique()
    )

    print(
        "动态股票池平均股票数：",
        membership_count.mean(),
    )

    print(
        "动态股票池最少股票数：",
        membership_count.min(),
    )

    print(
        "动态股票池最多股票数：",
        membership_count.max(),
    )

    print(
        "有效面板平均股票数：",
        panel_count.mean(),
    )

    print(
        "有效面板最少股票数：",
        panel_count.min(),
    )

    print(
        "有效面板最多股票数：",
        panel_count.max(),
    )

    print(
        "有效交易日期数：",
        panel_count.size,
    )

    print(
        "面板日期范围：",
        panel_df[
            "trade_date"
        ].min(),
        "至",
        panel_df[
            "trade_date"
        ].max(),
    )

    duplicate_count = (
        panel_df.duplicated(
            subset=[
                "stock",
                "trade_date",
            ]
        )
        .sum()
    )

    print(
        "股票日期重复行数：",
        duplicate_count,
    )

    print(
        "最终面板规模：",
        panel_df.shape,
    )

    print(
        "=" * 80
    )

    # 基础质量警告
    if duplicate_count > 0:

        print(
            "\n警告：面板存在"
            "股票日期重复记录。"
        )

    if (
        membership_count.mean()
        < 280
    ):

        print(
            "\n警告：动态股票池"
            "平均成分数明显低于300。"
        )

    if (
        snapshot_df[
            "con_code"
        ].nunique()
        <= 300
    ):

        print(
            "\n警告：历史成分股并集"
            "不超过300只，"
            "可能没有获得完整历史成分变化。"
        )


# ============================================================
# 14. 主程序
# ============================================================

def main():

    print(
        "=" * 80
    )

    print(
        "Build Dynamic HS300 Dataset "
        "2015-2024"
    )

    print(
        "=" * 80
    )

    # 1. 获取历史权重快照
    snapshot_df = (
        download_weight_snapshots()
    )

    # 2. 检查历史权重快照
    check_weight_snapshots(
        snapshot_df
    )

    # 3. 构建历史成分股并集
    stock_codes = (
        build_stock_union(
            snapshot_df
        )
    )

    # 4. 下载历史股票行情
    all_daily_df = (
        download_all_stocks(
            stock_codes
        )
    )

    # 5. 从真实行情生成交易日历
    trade_dates = (
        build_trade_calendar(
            all_daily_df
        )
    )

    # 6. 构建每日动态成分表
    membership_df = (
        build_daily_membership(
            snapshot_df,
            trade_dates,
        )
    )

    # 7. 构建最终动态研究面板
    panel_df = (
        build_dynamic_panel(
            membership_df,
            all_daily_df,
        )
    )

    # 8. 数据质量检查
    quality_check(
        snapshot_df,
        membership_df,
        panel_df,
    )

    print(
        "\n动态沪深300十年数据构建完成。"
    )


if __name__ == "__main__":
    main()