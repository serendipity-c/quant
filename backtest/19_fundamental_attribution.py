# -*- coding: utf-8 -*-
"""
模块③ 收尾：8 因子组合归因

目的：
    之前 5 因子模型归因「73% 选股」。补上价值/成长/杠杆后，
    重新归因，看「选股」里有多少其实是基本面因子在贡献。

运行：python backtest/19_fundamental_attribution.py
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
START, END = "20150101", "20241231"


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
    db = pd.read_csv(DB_PATH, dtype={"stock": str, "trade_date": str})
    db["trade_date"] = db["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8)
    db = db[["stock", "trade_date", "pb"]].copy()
    db["value"] = -pd.to_numeric(db["pb"], errors="coerce")

    fi = pd.read_csv(FI_PATH, dtype={"stock": str})
    fi["ann_date"] = pd.to_datetime(fi["ann_date"], errors="coerce").dt.strftime("%Y%m%d")
    fi = fi.dropna(subset=["ann_date"])
    for c in ["debt_to_assets", "or_yoy", "netprofit_yoy"]:
        fi[c] = pd.to_numeric(fi[c], errors="coerce")
    events = fi[["stock", "ann_date", "debt_to_assets", "or_yoy", "netprofit_yoy"]].sort_values(["stock", "ann_date"])

    left = daily_panel[["stock", "trade_date"]].drop_duplicates().copy()
    left["trade_date_int"] = left["trade_date"].astype(int)
    events = events.copy()
    events["ann_date_int"] = events["ann_date"].astype(int)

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

    left["growth"] = left["or_yoy"]
    left["leverage"] = left["debt_to_assets"]
    out = left[["stock", "trade_date", "growth", "leverage"]].merge(db, on=["stock", "trade_date"], how="left")
    return out[["stock", "trade_date", "value", "growth", "leverage"]]


def main():
    daily = lib.add_returns_and_beta(load_full_daily())
    daily["mom20"] = dsl.ts_pctchange(daily, "close", 20)
    daily["vol20"] = dsl.ts_std(daily, "return", 20)
    daily["ret_over_amount"] = daily["return"].abs() / (daily["amount"] + EPS)
    daily["amihud20"] = dsl.ts_mean(daily, "ret_over_amount", 20)
    # 3 个 alpha 因子
    daily["_neg_std252"] = -dsl.ts_std(daily, "return", 252)
    daily["LowVol_252D"] = dsl.rank_cs(daily, "_neg_std252")
    daily["_vol_mean20"] = dsl.ts_mean(daily, "vol", 20)
    daily["_close_ret20"] = dsl.ts_pctchange(daily, "close", 20)
    daily["VolRetDiv"] = dsl.rank_cs(daily, "_vol_mean20") - dsl.rank_cs(daily, "_close_ret20")
    daily["ExtremeRev"] = 1 - 2 * dsl.rank_cs(daily, "return")

    fund = build_fundamental(daily[["stock", "trade_date"]])

    panel = load_full_membership_with_weight().merge(
        daily[["stock", "trade_date", "return", "beta", "mom20", "vol20", "amihud20", "LowVol_252D", "VolRetDiv", "ExtremeRev"]],
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    ).merge(fund, on=["stock", "trade_date"], how="left")
    panel["size"] = np.log(panel["index_weight"] + EPS)

    exp_cols = ["beta", "size", "mom20", "vol20", "amihud20", "value", "growth", "leverage"]
    exp_names = ["市场", "规模", "动量", "波动率", "流动性", "价值", "成长", "杠杆"]

    for c in exp_cols:
        panel[c] = panel.groupby("stock")[c].shift(1)
    for c in exp_cols:
        panel[f"z_{c}"] = panel.groupby("trade_date")[c].transform(lambda s: (s - s.mean()) / s.std())
    z_cols = [f"z_{c}" for c in exp_cols]

    # 回归 + 残差
    reg = panel.dropna(subset=["return"] + z_cols).copy()
    f_records = []
    for date, g in reg.groupby("trade_date"):
        if len(g) < 50:
            continue
        y = g["return"].values
        X = np.column_stack([np.ones(len(g))] + [g[c].values for c in z_cols])
        b, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
        f_records.append({"trade_date": date, **{f"f_{c}": b[i + 1] for i, c in enumerate(exp_cols)}})
    f_df = pd.DataFrame(f_records).set_index("trade_date")

    reg = reg.merge(f_df.reset_index(), on="trade_date", how="left")
    reg["eps"] = reg["return"] - sum(reg[f"f_{c}"] * reg[f"z_{c}"] for c in exp_cols)

    # 合成组合
    for f in ["LowVol_252D", "VolRetDiv", "ExtremeRev"]:
        panel[f"{f}_z"] = dsl.zscore_cs(panel, f)
    panel["score"] = (panel["LowVol_252D_z"] + panel["VolRetDiv_z"] + panel["ExtremeRev_z"]) / 3

    all_dates = sorted(panel["trade_date"].unique())
    rebalance_dates = lib.month_end_dates(panel)
    weight_df = lib.build_rebalance_weights(panel, rebalance_dates, "score", beta_neutral=True)
    weight_mat = lib.build_daily_weight_matrix(weight_df, all_dates)
    w_held = weight_mat.shift(1).fillna(0.0)

    reg_eps = reg[["trade_date", "stock", "eps"]]
    eps_mat = reg_eps.pivot_table(index="trade_date", columns="stock", values="eps").reindex(index=w_held.index, columns=w_held.columns)
    z_mats = {c: panel.pivot_table(index="trade_date", columns="stock", values=c).reindex(index=w_held.index, columns=w_held.columns) for c in z_cols}
    f_series = f_df.reindex(w_held.index)

    contrib = {}
    for c, name in zip(exp_cols, exp_names):
        contrib[name] = (w_held * z_mats[f"z_{c}"]).sum(axis=1) * f_series[f"f_{c}"]
    contrib["选股(残差)"] = (w_held * eps_mat).sum(axis=1)

    r_mat = panel.pivot_table(index="trade_date", columns="stock", values="return").reindex(index=w_held.index, columns=w_held.columns)
    port_ret = (w_held * r_mat).sum(axis=1)

    mask = (w_held.index >= START) & (w_held.index <= END)
    total = {}
    for k in contrib:
        total[k] = contrib[k][mask].sum()

    print("=" * 72)
    print("8 因子组合归因（2015~2024 样本内）")
    print("=" * 72)
    print(f"{'收益来源':<14}{'累计贡献':>12}{'占比':>10}")
    print("-" * 72)
    summ = sum(total.values())
    style_sum = 0.0
    for name, val in total.items():
        pct = val / summ
        print(f"{name:<14}{val:>12.2%}{pct:>10.1%}")
        if name != "选股(残差)":
            style_sum += val
    print("-" * 72)
    print(f"{'选股占比(8因子)':<14}{total['选股(残差)']/summ:>12.1%}")
    print(f"{'风格占比(8因子)':<14}{style_sum/summ:>12.1%}")
    print(f"\n对比：5 因子模型下「选股」占比 = 73.0%")


if __name__ == "__main__":
    main()
