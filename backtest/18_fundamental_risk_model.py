# -*- coding: utf-8 -*-
"""
模块③ 收尾：补全 8 因子风险模型（+ 价值/成长/杠杆）

目的：
    把 5 因子量价风险模型升级为 8 因子，补上 3 个基本面因子，
    看「73% 选股」里有多少其实是价值/成长/杠杆在贡献。

3 个新因子：
    价值(Value)    = -pb（市净率取负，pb 越低越有价值）
    成长(Growth)   = 营收同比增速 or_yoy（财报，PIT 前填）
    杠杆(Leverage) = 资产负债率 debt_to_assets（财报，PIT 前填）

PIT 关键：财报按「公告日 ann_date」前填到日频，绝不用「报告期之后的财报」。

运行：python backtest/18_fundamental_risk_model.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_lib as lib
import factor_dsl as dsl

BASE_DIR = Path("data/hs300_2015_2024")
DB_PATH = BASE_DIR / "hs300_daily_basic.csv"
FI_PATH = BASE_DIR / "hs300_fina_indicator.csv"
EPS = 1e-8


def load_full_daily():
    old = lib.load_daily(BASE_DIR / "hs300_daily_all_stocks.csv")
    new = lib.load_daily(BASE_DIR / "hs300_daily_2026.csv")
    full = pd.concat([old, new], ignore_index=True)
    return full.drop_duplicates(["stock", "trade_date"]).sort_values(["stock", "trade_date"]).reset_index(drop=True)


def build_membership_with_weight(snapshots, trade_dates):
    snap = snapshots.copy()
    snap["trade_date"] = snap["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8)
    snap["con_code"] = snap["con_code"].astype(str)
    snap_dates = sorted(snap["trade_date"].unique())
    snap_groups = {d: g for d, g in snap.groupby("trade_date")}
    snap_array = np.array(snap_dates)
    rows = []
    for td in trade_dates:
        pos = np.searchsorted(snap_array, td, side="right") - 1
        if pos < 0:
            continue
        sd = snap_array[pos]
        m = snap_groups[sd][["con_code", "weight"]].rename(columns={"con_code": "stock", "weight": "index_weight"}).copy()
        m["trade_date"] = td
        rows.append(m)
    return pd.concat(rows, ignore_index=True)[["trade_date", "stock", "index_weight"]]


def load_full_membership_with_weight():
    old = pd.read_csv(BASE_DIR / "hs300_membership_daily.csv", dtype={"stock": str, "trade_date": str})
    old = old[["trade_date", "stock", "index_weight"]].copy()
    old["trade_date"] = old["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8)
    new_snap = pd.read_csv(BASE_DIR / "hs300_weight_snapshots_2026.csv", dtype={"con_code": str, "trade_date": str})
    new_daily = pd.read_csv(BASE_DIR / "hs300_daily_2026.csv", usecols=["trade_date"], dtype={"trade_date": str})
    new_dates = sorted(new_daily["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8).unique())
    new = build_membership_with_weight(new_snap, new_dates)
    full = pd.concat([old, new], ignore_index=True)
    return full.drop_duplicates(["stock", "trade_date"]).sort_values(["trade_date", "stock"]).reset_index(drop=True)


def build_fundamental(daily_panel):
    """构建 3 个基本面因子，返回 DataFrame [stock, trade_date, value, growth, leverage]。"""
    # ---- 价值：daily_basic 的 pb ----
    db = pd.read_csv(DB_PATH, dtype={"stock": str, "trade_date": str})
    db["trade_date"] = db["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8)
    db = db[["stock", "trade_date", "pb"]].copy()
    db["value"] = -pd.to_numeric(db["pb"], errors="coerce")   # 市净率取负，pb 越低越有价值

    # ---- 成长 / 杠杆：fina_indicator，按 ann_date PIT 前填 ----
    fi = pd.read_csv(FI_PATH, dtype={"stock": str})
    fi["ann_date"] = pd.to_datetime(fi["ann_date"], errors="coerce").dt.strftime("%Y%m%d")
    fi = fi.dropna(subset=["ann_date"])
    for c in ["debt_to_assets", "or_yoy", "netprofit_yoy"]:
        fi[c] = pd.to_numeric(fi[c], errors="coerce")
    events = fi[["stock", "ann_date", "debt_to_assets", "or_yoy", "netprofit_yoy"]].dropna(subset=["ann_date"])
    events = events.sort_values(["stock", "ann_date"])

    # 日频面板（用 daily 的 stock×trade_date 作为左表）
    left = daily_panel[["stock", "trade_date"]].drop_duplicates().copy()
    left["trade_date_int"] = left["trade_date"].astype(int)

    events = events.copy()
    events["ann_date_int"] = events["ann_date"].astype(int)
    events = events.sort_values(["stock", "ann_date_int"])

    # 手动 PIT 前填：对每只股票，用 searchsorted 找「最近的不超过 trade_date 的公告日」
    value_cols = ["debt_to_assets", "or_yoy", "netprofit_yoy"]
    for vc in value_cols:
        left[vc] = np.nan
    for stock, grp in events.groupby("stock"):
        ann = grp["ann_date_int"].values
        mask = (left["stock"] == stock).values
        if not mask.any():
            continue
        tds = left.loc[mask, "trade_date_int"].values
        pos = np.searchsorted(ann, tds, side="right") - 1
        valid = pos >= 0
        for vc in value_cols:
            vals = grp[vc].values
            filled = np.full(len(tds), np.nan)
            filled[valid] = vals[pos[valid]]
            left.loc[mask, vc] = filled

    left["growth"] = left["or_yoy"]              # 营收同比增速
    left["leverage"] = left["debt_to_assets"]    # 资产负债率

    # 合并价值 + 成长 + 杠杆
    out = left[["stock", "trade_date", "growth", "leverage"]].merge(
        db, on=["stock", "trade_date"], how="left"
    )
    return out[["stock", "trade_date", "value", "growth", "leverage"]]


def main():
    daily = lib.add_returns_and_beta(load_full_daily())
    daily["mom20"] = dsl.ts_pctchange(daily, "close", 20)
    daily["vol20"] = dsl.ts_std(daily, "return", 20)
    daily["ret_over_amount"] = daily["return"].abs() / (daily["amount"] + EPS)
    daily["amihud20"] = dsl.ts_mean(daily, "ret_over_amount", 20)

    fund = build_fundamental(daily[["stock", "trade_date"]])

    panel = load_full_membership_with_weight().merge(
        daily[["stock", "trade_date", "return", "beta", "mom20", "vol20", "amihud20"]],
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    ).merge(fund, on=["stock", "trade_date"], how="left")
    panel["size"] = np.log(panel["index_weight"] + EPS)

    exp_cols = ["beta", "size", "mom20", "vol20", "amihud20", "value", "growth", "leverage"]
    exp_names = ["市场", "规模", "动量", "波动率", "流动性", "价值", "成长", "杠杆"]

    for c in exp_cols:
        panel[c] = panel.groupby("stock")[c].shift(1)          # PIT 滞后一天
    for c in exp_cols:
        panel[f"z_{c}"] = panel.groupby("trade_date")[c].transform(lambda s: (s - s.mean()) / s.std())
    z_cols = [f"z_{c}" for c in exp_cols]

    reg = panel.dropna(subset=["return"] + z_cols)
    records = []
    for date, g in reg.groupby("trade_date"):
        if len(g) < 50:
            continue
        y = g["return"].values
        X = np.column_stack([np.ones(len(g))] + [g[c].values for c in z_cols])
        b, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
        records.append({"trade_date": date, **{f"f_{c}": b[i + 1] for i, c in enumerate(exp_cols)}})
    f = pd.DataFrame(records).sort_values("trade_date").reset_index(drop=True)

    TRADING_DAYS = 252
    print("=" * 72)
    print("8 因子风险模型：纯因子收益（2015~2026）")
    print("=" * 72)
    print(f"{'风格因子':<10}{'年化收益':>12}{'夏普':>8}")
    print("-" * 72)
    for name, c in zip(exp_names, exp_cols):
        s = f[f"f_{c}"]
        ann = s.mean() * TRADING_DAYS
        vol = s.std(ddof=1) * np.sqrt(TRADING_DAYS)
        print(f"{name:<10}{ann:>12.2%}{ann / vol:>8.2f}")
    print("-" * 72)
    print("对比 5 因子模型时，波动率因子夏普 = 0.71（低波动 alpha）")

    f.to_csv(Path("backtest/risk_model_8factor.csv"), index=False, encoding="utf-8-sig")
    print(f"\n因子收益已保存：backtest/risk_model_8factor.csv")


if __name__ == "__main__":
    main()
