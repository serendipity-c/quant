# -*- coding: utf-8 -*-
"""
脚本23：下载 2025-2026 年沪深300 扩展数据（用于样本外检测）

目的：
    现有数据只到 2024-12-31。为做「2024~2026.06」样本外检测，
    需补下 2025-01 ~ 2026-06 的：
      1. 沪深300 成分股权重快照（index_weight）
      2. 全部历史成分股并集的日行情（daily）

做法（不覆盖原文件，写新文件）：
    - hs300_weight_snapshots_2026.csv   2025-2026 权重快照
    - hs300_daily_2026.csv              2025-2026 日行情（全部并集股票）

运行：python 脚本/23_extend_data_2026.py
"""
import time
from pathlib import Path

import pandas as pd
import tushare as ts

INDEX_CODE = "000300.SH"
EXT_START = "20250101"
EXT_END = "20260630"
API_SLEEP = 0.12

BASE_DIR = Path("data/hs300_2015_2024")
SNAP_2026 = BASE_DIR / "hs300_weight_snapshots_2026.csv"
DAILY_2026 = BASE_DIR / "hs300_daily_2026.csv"
CACHE_DIR = BASE_DIR / "daily_by_stock_2026"

ts.set_token("74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a")
pro = ts.pro_api()

CACHE_DIR.mkdir(parents=True, exist_ok=True)


def clean_date(series):
    return series.astype(str).str.replace(".0", "", regex=False).str.zfill(8)


# ---------------- 1. 下载 2025-2026 权重快照 ----------------
def download_snapshots():
    month_starts = pd.date_range("2025-01-01", "2026-06-01", freq="MS")
    snap_list = []
    for ms in month_starts:
        me = ms + pd.offsets.MonthEnd(0)
        s, e = ms.strftime("%Y%m%d"), me.strftime("%Y%m%d")
        print(f"[快照] {s} ~ {e}")
        try:
            tmp = pro.index_weight(index_code=INDEX_CODE, start_date=s, end_date=e)
            if tmp is not None and not tmp.empty:
                snap_list.append(tmp[["index_code", "con_code", "trade_date", "weight"]])
        except Exception as ex:
            print(f"  快照下载失败 {s}: {ex}")
        time.sleep(API_SLEEP)

    snap = pd.concat(snap_list, ignore_index=True)
    snap["trade_date"] = clean_date(snap["trade_date"])
    snap["con_code"] = snap["con_code"].astype(str)
    snap = snap.drop_duplicates(["trade_date", "con_code"], keep="last")
    snap.to_csv(SNAP_2026, index=False, encoding="utf-8-sig")
    print(f"\n2025-2026 快照已保存：{SNAP_2026}，共 {len(snap)} 条，覆盖 {snap['trade_date'].nunique()} 个快照日")
    return snap


# ---------------- 2. 确定股票并集 ----------------
def get_union(snap_2026):
    old_snap = pd.read_csv(BASE_DIR / "hs300_weight_snapshots.csv", usecols=["con_code"], dtype=str)
    old_daily = pd.read_csv(BASE_DIR / "hs300_daily_all_stocks.csv", usecols=["stock"], dtype=str)
    union = set(old_snap["con_code"]) | set(snap_2026["con_code"]) | set(old_daily["stock"])
    print(f"股票并集数量：{len(union)}")
    return sorted(union)


# ---------------- 3. 下载 2025-2026 日行情 ----------------
def download_daily(stock_codes):
    all_list = []
    failed = []
    for i, stock in enumerate(stock_codes, 1):
        cache = CACHE_DIR / f"{stock}.csv"
        if cache.exists():
            df = pd.read_csv(cache, dtype={"stock": str, "trade_date": str})
        else:
            try:
                df = pro.daily(ts_code=stock, start_date=EXT_START, end_date=EXT_END)
                df = df if df is not None else pd.DataFrame()
            except Exception as ex:
                failed.append((stock, str(ex)))
                df = pd.DataFrame()
            if not df.empty:
                df["stock"] = stock
                df["trade_date"] = clean_date(df["trade_date"])
                for c in ["open", "high", "low", "close", "pre_close", "change", "pct_chg", "vol", "amount"]:
                    if c in df.columns:
                        df[c] = pd.to_numeric(df[c], errors="coerce")
                df = df[["ts_code", "trade_date", "open", "high", "low", "close",
                         "pre_close", "change", "pct_chg", "vol", "amount", "stock"]]
                df.to_csv(cache, index=False, encoding="utf-8-sig")
            time.sleep(API_SLEEP)

        if not df.empty:
            all_list.append(df)
        if i % 100 == 0 or i == len(stock_codes):
            print(f"[日行情] {i}/{len(stock_codes)}  成功 {len(all_list)}  失败 {len(failed)}")

    if failed:
        pd.DataFrame(failed, columns=["stock", "error"]).to_csv(BASE_DIR / "failed_daily_2026.csv", index=False, encoding="utf-8-sig")
        print(f"\n失败股票数：{len(failed)}（已存 failed_daily_2026.csv）")

    daily = pd.concat(all_list, ignore_index=True)
    daily.to_csv(DAILY_2026, index=False, encoding="utf-8-sig")
    print(f"\n2025-2026 日行情已保存：{DAILY_2026}，规模 {daily.shape}，覆盖 {daily['stock'].nunique()} 只股票")
    return daily


if __name__ == "__main__":
    snap = download_snapshots()
    union = get_union(snap)
    download_daily(union)
    print("\n扩展数据下载完成。")
