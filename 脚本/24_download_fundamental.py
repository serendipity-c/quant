# -*- coding: utf-8 -*-
"""
脚本24：下载沪深300 基本面数据（估值 + 财务指标）

目的：
    补全 8 因子风险模型缺失的 3 个基本面因子所需数据：
      - daily_basic   ：日频估值（pe_ttm, pb）→ 价值因子
      - fina_indicator：季度财务（资产负债率、营收/净利同比）→ 杠杆、成长因子

保存（不覆盖原文件）：
    hs300_daily_basic.csv      日频估值
    hs300_fina_indicator.csv   季度财务（含 ann_date 公告日，用于 PIT 前填）

运行：python 脚本/24_download_fundamental.py
"""
import time
from pathlib import Path

import pandas as pd
import tushare as ts

BASE_DIR = Path("data/hs300_2015_2024")
DB_PATH = BASE_DIR / "hs300_daily_basic.csv"
FI_PATH = BASE_DIR / "hs300_fina_indicator.csv"

ts.set_token("74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a")
pro = ts.pro_api()


def get_stocks():
    old = pd.read_csv(BASE_DIR / "hs300_daily_all_stocks.csv", usecols=["stock"], dtype=str)
    new = pd.read_csv(BASE_DIR / "hs300_daily_2026.csv", usecols=["stock"], dtype=str)
    return sorted(set(old["stock"]) | set(new["stock"]))


def download_daily_basic(stocks):
    rows = []
    for i, s in enumerate(stocks, 1):
        try:
            tmp = pro.daily_basic(ts_code=s, start_date="20150101", end_date="20260630")
            if tmp is not None and not tmp.empty:
                tmp["stock"] = s
                rows.append(tmp[["ts_code", "trade_date", "pe_ttm", "pb", "total_mv", "circ_mv", "stock"]])
        except Exception:
            pass
        if i % 100 == 0 or i == len(stocks):
            print(f"[daily_basic] {i}/{len(stocks)}")
        time.sleep(0.12)
    df = pd.concat(rows, ignore_index=True)
    df.to_csv(DB_PATH, index=False, encoding="utf-8-sig")
    print(f"daily_basic 已保存：{DB_PATH}，{len(df)} 行，覆盖 {df['stock'].nunique()} 只股票")


def download_fina_indicator(stocks):
    rows = []
    for i, s in enumerate(stocks, 1):
        try:
            # start_date 留 2014 一年，保证 2015 年初有财报可前填
            tmp = pro.fina_indicator(ts_code=s, start_date="20140101", end_date="20260630")
            if tmp is not None and not tmp.empty:
                tmp["stock"] = s
                rows.append(tmp[["ts_code", "ann_date", "end_date", "debt_to_assets", "or_yoy", "netprofit_yoy", "roe", "stock"]])
        except Exception:
            pass
        if i % 100 == 0 or i == len(stocks):
            print(f"[fina_indicator] {i}/{len(stocks)}")
        time.sleep(0.12)
    df = pd.concat(rows, ignore_index=True)
    df.to_csv(FI_PATH, index=False, encoding="utf-8-sig")
    print(f"fina_indicator 已保存：{FI_PATH}，{len(df)} 行，覆盖 {df['stock'].nunique()} 只股票")


if __name__ == "__main__":
    stocks = get_stocks()
    print(f"股票并集：{len(stocks)} 只")
    download_daily_basic(stocks)
    download_fina_indicator(stocks)
    print("基本面数据下载完成。")
