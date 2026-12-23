# -*- coding: utf-8 -*-
"""
模块③ 第3课：组合风险归因

目的：
    把 3 因子合成组合的收益，拆成「市场/规模/动量/波动率/流动性 各贡献多少 + 选股贡献多少」，
    回答「样本内 0.82 的夏普里，多少是风格 beta 送的，多少是真本事」。

原理（因子模型 r_i = Σ X_ik·f_k + ε_i）：
    组合收益 = Σ_i w_i·r_i
             = Σ_k (Σ_i w_i·X_ik)·f_k + Σ_i w_i·ε_i
             = Σ_k (组合对因子k的暴露)·f_k + 选股残差
    即：先算组合在每个因子上的净暴露，乘以该因子收益，加总，再加残差。

运行：python backtest/11_portfolio_attribution.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_lib as lib
import factor_dsl as dsl

BASE_DIR = Path("data/hs300_2015_2024")
EPS = 1e-8
START, END = "20150101", "20241231"   # 样本内（对应 0.82 夏普那段）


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


def main():
    # ---- 1. 暴露 + 因子 ----
    daily = lib.add_returns_and_beta(load_full_daily())
    daily["mom20"] = dsl.ts_pctchange(daily, "close", 20)
    daily["vol20"] = dsl.ts_std(daily, "return", 20)
    daily["ret_over_amount"] = daily["return"].abs() / (daily["amount"] + EPS)
    daily["amihud20"] = dsl.ts_mean(daily, "ret_over_amount", 20)
    # 3 个合成因子
    daily["_neg_std252"] = -dsl.ts_std(daily, "return", 252)
    daily["LowVol_252D"] = dsl.rank_cs(daily, "_neg_std252")
    daily["_vol_mean20"] = dsl.ts_mean(daily, "vol", 20)
    daily["_close_ret20"] = dsl.ts_pctchange(daily, "close", 20)
    daily["VolRetDiv"] = dsl.rank_cs(daily, "_vol_mean20") - dsl.rank_cs(daily, "_close_ret20")
    daily["ExtremeRev"] = 1 - 2 * dsl.rank_cs(daily, "return")

    panel = load_full_membership_with_weight().merge(
        daily[["stock", "trade_date", "return", "beta", "mom20", "vol20", "amihud20",
               "LowVol_252D", "VolRetDiv", "ExtremeRev"]],
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    )
    panel["size"] = np.log(panel["index_weight"] + EPS)

    exp_cols = ["beta", "size", "mom20", "vol20", "amihud20"]

    # 暴露滞后一天（PIT），再截面 Z-score
    for c in exp_cols:
        panel[c] = panel.groupby("stock")[c].shift(1)
    for c in exp_cols:
        panel[f"z_{c}"] = panel.groupby("trade_date")[c].transform(lambda s: (s - s.mean()) / s.std())
    z_cols = [f"z_{c}" for c in exp_cols]

    # ---- 2. 横截面回归，得到因子收益 f(t) 和残差 ε_i(t) ----
    reg = panel.dropna(subset=["return"] + z_cols).copy()
    # 先算每天的因子收益
    f_records = []
    for date, g in reg.groupby("trade_date"):
        if len(g) < 50:
            continue
        y = g["return"].values
        X = np.column_stack([np.ones(len(g))] + [g[c].values for c in z_cols])
        b, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
        f_records.append({"trade_date": date, "f0": b[0],
                          "f_beta": b[1], "f_size": b[2], "f_mom": b[3], "f_vol": b[4], "f_liq": b[5]})
    f_df = pd.DataFrame(f_records).set_index("trade_date")

    # 算残差：ε = return - (f0 + Σ f_k·z_k)
    reg = reg.merge(f_df.reset_index(), on="trade_date", how="left")
    reg["eps"] = reg["return"] - (reg["f0"] + reg["f_beta"] * reg["z_beta"] + reg["f_size"] * reg["z_size"]
                                  + reg["f_mom"] * reg["z_mom20"] + reg["f_vol"] * reg["z_vol20"]
                                  + reg["f_liq"] * reg["z_amihud20"])

    # ---- 3. 合成组合权重（等权，beta 中性）----
    for f in ["LowVol_252D", "VolRetDiv", "ExtremeRev"]:
        panel[f"{f}_z"] = dsl.zscore_cs(panel, f)
    panel["score"] = (panel["LowVol_252D_z"] + panel["VolRetDiv_z"] + panel["ExtremeRev_z"]) / 3

    all_dates = sorted(panel["trade_date"].unique())
    rebalance_dates = lib.month_end_dates(panel)
    weight_df = lib.build_rebalance_weights(panel, rebalance_dates, "score", beta_neutral=True)
    weight_mat = lib.build_daily_weight_matrix(weight_df, all_dates)

    # 权重对齐：w(t) 持有到 t+1，所以「第 t 天持有的权重」= w(t-1)
    w_held = weight_mat.shift(1).fillna(0.0)

    # ---- 4. 归因 ----
    # 把残差和 z 暴露转成 (日期×股票) 矩阵，与 w_held 对齐
    def to_matrix(panel, col):
        m = panel.pivot_table(index="trade_date", columns="stock", values=col)
        return m.reindex(index=w_held.index, columns=w_held.columns)

    # 残差矩阵
    reg_eps = reg[["trade_date", "stock", "eps"]]
    eps_mat = reg_eps.pivot_table(index="trade_date", columns="stock", values="eps").reindex(index=w_held.index, columns=w_held.columns)

    z_mats = {c: to_matrix(panel, c) for c in z_cols}

    # 组合对每个因子的净暴露 E_k(t) = Σ w_held·z_k
    f_series = f_df.reindex(w_held.index)  # 因子收益，索引对齐

    contrib = {}
    contrib["market"] = (w_held * z_mats["z_beta"]).sum(axis=1) * f_series["f_beta"]
    contrib["size"] = (w_held * z_mats["z_size"]).sum(axis=1) * f_series["f_size"]
    contrib["momentum"] = (w_held * z_mats["z_mom20"]).sum(axis=1) * f_series["f_mom"]
    contrib["volatility"] = (w_held * z_mats["z_vol20"]).sum(axis=1) * f_series["f_vol"]
    contrib["liquidity"] = (w_held * z_mats["z_amihud20"]).sum(axis=1) * f_series["f_liq"]
    contrib["idiosyncratic(选股)"] = (w_held * eps_mat).sum(axis=1)

    # 组合真实收益（验证用）
    r_mat = panel.pivot_table(index="trade_date", columns="stock", values="return").reindex(index=w_held.index, columns=w_held.columns)
    port_ret = (w_held * r_mat).sum(axis=1)

    # 限制到样本内
    mask = (w_held.index >= START) & (w_held.index <= END)
    for k in contrib:
        contrib[k] = contrib[k][mask].sum()
    port_ret_total = port_ret[mask].sum()

    # ---- 5. 输出 ----
    print("=" * 72)
    print("3 因子合成组合 风险归因（2015~2024 样本内）")
    print("=" * 72)
    print(f"{'收益来源':<22}{'累计贡献':>14}{'占比':>10}")
    print("-" * 72)
    total_attrib = sum(contrib.values())
    for name, val in contrib.items():
        pct = val / total_attrib if total_attrib != 0 else np.nan
        print(f"{name:<22}{val:>13.2%}{pct:>10.1%}")
    print("-" * 72)
    print(f"{'归因合计':<22}{total_attrib:>13.2%}")
    print(f"{'组合实际收益':<22}{port_ret_total:>13.2%}")
    print(f"{'误差(应≈0)':<22}{(total_attrib - port_ret_total):>13.2%}")


if __name__ == "__main__":
    main()
