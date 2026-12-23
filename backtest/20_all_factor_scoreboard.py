# -*- coding: utf-8 -*-
"""
项目总览：所有因子的 IC / ICIR / 回测计分板

目的：
    把项目里 4 类因子的检验结果放到同一张表里，方便横向对比：
        A. 30 个库因子（F01~F30，ML 特征）    —— IC / ICIR / t值 / 胜率 / OOS IC / 多空回测
        B. 3 个 alpha 因子（LowVol/量价背离/极端反转）—— 全期 + 样本内外拆分回测
        C. ML 因子（walk-forward 样本外）     —— OOS IC / ICIR / 回测
        D. 8 个风格因子（风险模型纯因子收益） —— 年化 / 夏普 / 回撤 + 样本内外拆分

    指标口径（与教学一致）：
        IC    = 每日截面 Spearman(因子, future_return1) 的均值
        ICIR  = mean(IC) / std(IC)        （日频，未年化）
        t值   = mean(IC) / se(IC)，se = std/√N，检验 IC 是否显著异于 0
        回测  = 月频 5 分组多空 + beta 中性 + 万5 成本（同 backtest_lib）

运行：python backtest/20_all_factor_scoreboard.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer

import backtest_lib as lib
import factor_dsl as dsl

BASE_DIR = Path("data/hs300_2015_2024")
PANEL_PATH = Path("factor_library/ml_feature_panel.csv")
RISK8_PATH = Path("backtest/risk_model_8factor.csv")
EPS = 1e-8
IS_END = "20231231"
OOS_START = "20240101"
TEST_YEARS = ["2020", "2021", "2022", "2023", "2024", "2025", "2026"]


def load_full_daily():
    old = lib.load_daily(BASE_DIR / "hs300_daily_all_stocks.csv")
    new = lib.load_daily(BASE_DIR / "hs300_daily_2026.csv")
    full = pd.concat([old, new], ignore_index=True)
    return full.drop_duplicates(["stock", "trade_date"]).sort_values(["stock", "trade_date"]).reset_index(drop=True)


def build_membership(snapshots, trade_dates):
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
        m = snap_groups[sd][["con_code"]].rename(columns={"con_code": "stock"}).copy()
        m["trade_date"] = td
        rows.append(m)
    return pd.concat(rows, ignore_index=True)[["trade_date", "stock"]]


def load_full_membership():
    old = lib.load_membership(BASE_DIR / "hs300_membership_daily.csv")
    new_snap = pd.read_csv(BASE_DIR / "hs300_weight_snapshots_2026.csv", dtype={"con_code": str, "trade_date": str})
    new_daily = pd.read_csv(BASE_DIR / "hs300_daily_2026.csv", usecols=["trade_date"], dtype={"trade_date": str})
    new_dates = sorted(new_daily["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8).unique())
    new = build_membership(new_snap, new_dates)
    full = pd.concat([old, new], ignore_index=True)
    return full.drop_duplicates(["stock", "trade_date"]).sort_values(["trade_date", "stock"]).reset_index(drop=True)


def ic_series(df, factor, ret="future_return1"):
    """每日截面 Spearman IC 序列（向量化：秩的皮尔逊相关）。"""
    tmp = df[["trade_date", factor, ret]].dropna().copy()
    tmp["fr"] = tmp.groupby("trade_date")[factor].rank(pct=True)
    tmp["rr"] = tmp.groupby("trade_date")[ret].rank(pct=True)
    tmp["fr_d"] = tmp["fr"] - tmp.groupby("trade_date")["fr"].transform("mean")
    tmp["rr_d"] = tmp["rr"] - tmp.groupby("trade_date")["rr"].transform("mean")
    num = (tmp["fr_d"] * tmp["rr_d"]).groupby(tmp["trade_date"]).sum()
    den = np.sqrt((tmp["fr_d"] ** 2).groupby(tmp["trade_date"]).sum() * (tmp["rr_d"] ** 2).groupby(tmp["trade_date"]).sum())
    return (num / den).dropna()


def ic_summary(ics, start=None, end=None):
    s = ics
    if start is not None:
        s = s[(s.index >= start) & (s.index <= end)]
    s = s.dropna()
    if len(s) == 0 or s.std(ddof=1) == 0:
        return np.nan, np.nan, np.nan, np.nan
    m = s.mean()
    icir = m / s.std(ddof=1)
    t = m / (s.std(ddof=1) / np.sqrt(len(s)))
    win = (s > 0).mean()
    return m, icir, t, win


def run_backtest(panel, factor, rm=None, mkt=None):
    """月频 5 分组多空 + beta 中性回测，返回全期指标。"""
    all_dates = sorted(panel["trade_date"].unique())
    reb = lib.month_end_dates(panel)
    w = lib.build_rebalance_weights(panel, reb, factor, beta_neutral=True)
    if w.empty:
        return None
    wm = lib.build_daily_weight_matrix(w, all_dates)
    if rm is None:
        rm = lib.build_daily_return_matrix(panel, wm.index, wm.columns)
    else:
        rm = rm.reindex(index=wm.index, columns=wm.columns)
    if mkt is None:
        mkt = rm.mean(axis=1)
    return lib.evaluate(wm, rm, mkt), wm, rm, mkt


def slice_metrics(wm, rm, mkt, start, end):
    """在全期权重矩阵上按日期切片，算子区间绩效（权重仍按全期月历构建）。"""
    mask = (wm.index >= start) & (wm.index <= end)
    return lib.evaluate(wm.loc[mask], rm.loc[mask], mkt.loc[mask])


def main():
    print("加载数据（完整历史，算 beta）……")
    daily = lib.add_returns_and_beta(load_full_daily())
    daily["future_return5"] = daily.groupby("stock")["close"].transform(lambda s: s.shift(-5) / s - 1)

    # ============ A. 30 个库因子 ============
    print("\n" + "=" * 96)
    print("A. 30 个库因子计分板（2015~2026.06，IC 对 future_return1）")
    print("=" * 96)
    panel30 = pd.read_csv(PANEL_PATH, dtype={"stock": str, "trade_date": str})
    panel30 = panel30.merge(
        daily[["stock", "trade_date", "beta", "future_return5"]],
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    )
    factor_cols = [c for c in panel30.columns if c.startswith("F")]

    rm30 = None
    mkt30 = None
    rows = []
    for f in factor_cols:
        ics = ic_series(panel30, f)
        m, icir, t, win = ic_summary(ics)
        m_oos, _, _, _ = ic_summary(ics, OOS_START, "99999999")
        out = run_backtest(panel30, f, rm=rm30, mkt=mkt30)
        bt, wm, rm, mkt = out
        rm30, mkt30 = rm, mkt
        rows.append({
            "因子": f, "IC": m, "ICIR": icir, "t值": t, "IC胜率": win, "OOS_IC": m_oos,
            "年化": bt["annual_ret"], "夏普": bt["sharpe"], "回撤": bt["max_dd"],
            "年换手": bt["annualized_turnover"], "实现β": bt["realized_beta"],
        })
    dfA = pd.DataFrame(rows)
    print(f"{'因子':<28}{'IC':>8}{'ICIR':>8}{'t值':>8}{'胜率':>8}{'OOS_IC':>9}{'年化':>9}{'夏普':>7}{'回撤':>8}{'年换手':>8}")
    print("-" * 96)
    for _, r in dfA.iterrows():
        print(f"{r['因子']:<28}{r['IC']:>8.4f}{r['ICIR']:>8.3f}{r['t值']:>8.2f}{r['IC胜率']:>8.1%}"
              f"{r['OOS_IC']:>9.4f}{r['年化']:>9.2%}{r['夏普']:>7.2f}{r['回撤']:>8.1%}{r['年换手']:>8.1f}")
    dfA.to_csv("research_results/scoreboard_30_factors.csv", index=False, encoding="utf-8-sig")

    # ============ B. 3 个 alpha 因子（含样本内外拆分） ============
    print("\n" + "=" * 96)
    print("B. 3 个 alpha 因子计分板（全期 2015~2026.06，回测按 IS/OOS 拆分）")
    print("=" * 96)
    d = daily
    d["_neg_std252"] = -dsl.ts_std(d, "return", 252)
    d["LowVol_252D"] = dsl.rank_cs(d, "_neg_std252")
    d["_vol_mean20"] = dsl.ts_mean(d, "vol", 20)
    d["_close_ret20"] = dsl.ts_pctchange(d, "close", 20)
    d["VolRetDiv"] = dsl.rank_cs(d, "_vol_mean20") - dsl.rank_cs(d, "_close_ret20")
    d["ExtremeRev"] = 1 - 2 * dsl.rank_cs(d, "return")

    panelB = load_full_membership().merge(
        d[["stock", "trade_date", "return", "future_return1", "beta",
           "LowVol_252D", "VolRetDiv", "ExtremeRev"]],
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    )
    rows = []
    for f in ["LowVol_252D", "VolRetDiv", "ExtremeRev"]:
        ics = ic_series(panelB, f)
        m, icir, t, win = ic_summary(ics)
        bt, wm, rm, mkt = run_backtest(panelB, f)
        is_m = slice_metrics(wm, rm, mkt, "20150101", IS_END)
        oos_m = slice_metrics(wm, rm, mkt, OOS_START, "99999999")
        rows.append({
            "因子": f, "IC": m, "ICIR": icir, "t值": t, "IC胜率": win,
            "年化_全期": bt["annual_ret"], "夏普_全期": bt["sharpe"], "回撤_全期": bt["max_dd"], "年换手": bt["annualized_turnover"],
            "年化_IS": is_m["annual_ret"], "夏普_IS": is_m["sharpe"],
            "年化_OOS": oos_m["annual_ret"], "夏普_OOS": oos_m["sharpe"], "回撤_OOS": oos_m["max_dd"],
        })
    dfB = pd.DataFrame(rows)
    print(f"{'因子':<14}{'IC':>8}{'ICIR':>8}{'t值':>8}{'胜率':>8}{'年化_全期':>10}{'夏普_全期':>9}{'回撤':>8}"
          f"{'年化_IS':>9}{'夏普_IS':>8}{'年化_OOS':>10}{'夏普_OOS':>9}{'回撤_OOS':>9}")
    print("-" * 96)
    for _, r in dfB.iterrows():
        print(f"{r['因子']:<14}{r['IC']:>8.4f}{r['ICIR']:>8.3f}{r['t值']:>8.2f}{r['IC胜率']:>8.1%}"
              f"{r['年化_全期']:>10.2%}{r['夏普_全期']:>9.2f}{r['回撤_全期']:>8.1%}"
              f"{r['年化_IS']:>9.2%}{r['夏普_IS']:>8.2f}{r['年化_OOS']:>10.2%}{r['夏普_OOS']:>9.2f}{r['回撤_OOS']:>9.1%}")
    dfB.to_csv("research_results/scoreboard_alpha_factors.csv", index=False, encoding="utf-8-sig")

    # ============ C. ML 因子（walk-forward 样本外） ============
    print("\n" + "=" * 96)
    print("C. ML 因子（walk-forward 逐年重训，样本外 2020~2026.06）")
    print("=" * 96)
    panelML = panel30.dropna(subset=["future_return5"]).copy()
    all_preds = []
    for y in TEST_YEARS:
        y_start = y + "0101"
        y_end = str(int(y) + 1) + "0101" if y != "2026" else "20260701"
        train = panelML[panelML["trade_date"] < y_start]
        test = panelML[(panelML["trade_date"] >= y_start) & (panelML["trade_date"] < y_end)].copy()
        if test.empty:
            continue
        imputer = SimpleImputer(strategy="median")
        X_train = imputer.fit_transform(train[factor_cols])
        X_test = imputer.transform(test[factor_cols])
        ml = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_depth=6, random_state=42)
        ml.fit(X_train, train["future_return5"].values)
        test["pred"] = ml.predict(X_test)
        all_preds.append(test[["trade_date", "stock", "pred", "future_return1", "beta"]])
        print(f"  [{y}] 训练 {len(train)} 行 → 预测 {len(test)} 行")
    oos = pd.concat(all_preds, ignore_index=True)

    ics = ic_series(oos, "pred", "future_return1")
    m, icir, t, win = ic_summary(ics)
    bt, wm, rm, mkt = run_backtest(oos, "pred")
    print(f"\n  ML 因子 OOS：IC = {m:+.4f}  ICIR = {icir:.3f}  t值 = {t:.2f}  IC胜率 = {win:.1%}")
    print(f"  回测（2020~2026.06，beta 中性多空）：年化 {bt['annual_ret']:.2%}  夏普 {bt['sharpe']:.2f}  "
          f"回撤 {bt['max_dd']:.1%}  年换手 {bt['annualized_turnover']:.1f}")
    pd.DataFrame([{"因子": "ML_walkforward", "OOS_IC": m, "OOS_ICIR": icir, "t值": t, "IC胜率": win,
                   "年化": bt["annual_ret"], "夏普": bt["sharpe"], "回撤": bt["max_dd"],
                   "年换手": bt["annualized_turnover"], "实现β": bt["realized_beta"], "区间": "2020~2026.06"}]
                 ).to_csv("research_results/scoreboard_ml_factor.csv", index=False, encoding="utf-8-sig")

    # ============ D. 8 个风格因子（风险模型纯因子收益） ============
    print("\n" + "=" * 96)
    print("D. 8 个风格因子（纯因子收益序列，2015~2026）")
    print("=" * 96)
    f8 = pd.read_csv(RISK8_PATH, dtype={"trade_date": str}).sort_values("trade_date").set_index("trade_date")
    name_map = [("f_beta", "市场β"), ("f_size", "规模"), ("f_mom20", "动量"), ("f_vol20", "波动率"),
                ("f_amihud20", "流动性"), ("f_value", "价值"), ("f_growth", "成长"), ("f_leverage", "杠杆")]
    rows = []
    for col, name in name_map:
        s = f8[col].dropna()
        ann = s.mean() * 252
        sharpe = ann / (s.std(ddof=1) * np.sqrt(252))
        nav = (1 + s).cumprod()
        mdd = (1 - nav / nav.cummax()).max()
        s_is = s[s.index <= IS_END]
        s_oos = s[s.index >= OOS_START]
        rows.append({"风格因子": name, "年化": ann, "夏普": sharpe, "最大回撤": mdd,
                     "年化_IS": s_is.mean() * 252, "年化_OOS": s_oos.mean() * 252})
    dfD = pd.DataFrame(rows)
    print(f"{'风格因子':<10}{'年化':>10}{'夏普':>8}{'最大回撤':>10}{'年化_IS':>10}{'年化_OOS':>10}")
    print("-" * 96)
    for _, r in dfD.iterrows():
        print(f"{r['风格因子']:<10}{r['年化']:>10.2%}{r['夏普']:>8.2f}{r['最大回撤']:>10.1%}"
              f"{r['年化_IS']:>10.2%}{r['年化_OOS']:>10.2%}")
    dfD.to_csv("research_results/scoreboard_style_factors.csv", index=False, encoding="utf-8-sig")

    print("\n全部结果已保存到 research_results/scoreboard_*.csv")


if __name__ == "__main__":
    main()
