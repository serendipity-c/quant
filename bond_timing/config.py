# -*- coding: utf-8 -*-
"""项目全局参数：所有可调参数集中在此，禁止散落在各模块。

口径均已于第二阶段与用户确认（2026-10-16）：
  研究序列 = 重建「持仓量最大」主力连续 + 比例后复权
  价格字段 = 收盘价（信号与回测），结算价作稳健性对照
  成交假设 = t 收盘出信号、t+1 开盘价成交；单边成本万1（含手续费+滑点，假设值）
  样本划分 = 时间顺序：训练 ≤2023-12-29，样本外 2024-01-02 起
"""
from __future__ import annotations

from pathlib import Path

# ---------- 路径 ----------
PROJECT_ROOT = Path(__file__).resolve().parent
DATA_RAW = PROJECT_ROOT.parent / "data" / "raw" / "国债期货数据.xlsx"  # 原始文件，只读
OUTPUT_DIR = PROJECT_ROOT / "output"        # 所有结果输出目录

# ---------- 品种与序列 ----------
PRODUCT = "T"                 # 10年期国债期货
MAIN_CRITERION = "oi"         # 主力判定：持仓量最大（volume 可选）
PRICE_FIELD = "close"         # 信号与回测价格字段（复权后 adj_close）
ROBUST_PRICE_FIELD = "settle" # 稳健性对照字段

# ---------- 因子参数 ----------
MOMENTUM_WINDOWS = [5, 10, 20]   # 动量回看周期（交易日）
REVERSAL_WINDOWS = [1, 3, 5]     # 反转回看周期（注意：同周期下反转=-动量，非独立信息源）
VOL_WINDOWS = [5, 10, 20]        # 波动率回看周期
FORWARD_HORIZONS = [1, 5]        # IC 预测期限（未来 1 / 5 个交易日收益）

# ---------- 回测口径 ----------
ANNUALIZATION = 252          # 年化交易日数
COST_ONE_WAY = 0.0001        # 单边成本万1（手续费+1个最小变动价位滑点，假设值，非实盘报价）
COST_SENSITIVITY = [0.00005, 0.0002]  # 成本敏感性：万0.5 / 万2
RF_ANNUAL = 0.0              # 夏普比率无风险利率假设（国债期货保证金交易，以0计并注明）
WIN_RATE_BASIS = "daily"     # 胜率口径：日收益>0 占比

# ---------- 多因子组合 ----------
ZSCORE_WINDOW = 504          # 因子标准化滚动窗口（2年），min_periods 取一半
ZSCORE_MIN_PERIODS = 252
CORR_DROP_THRESHOLD = 0.90   # 训练期因子相关性高于此值时去重（保留训练期|IC|更高者）
SIGNAL_THRESHOLD = 0.5       # 组合 z 分数多空阈值：|z|>0.5 开仓，否则空仓
TARGET_VOL_ANNUAL = None     # 波动率目标（年化）；None = 用训练期主力收益波动（不放大杠杆）
POSITION_CAP = 1.0           # 仓位上限，禁止杠杆放大

# ---------- 样本划分 ----------
TRAIN_END = "2023-12-29"     # 训练期截止（含）
TEST_START = "2024-01-02"    # 样本外起始

# ---------- 分组测试 ----------
GROUP_QUANTILES = [0, 1 / 3, 2 / 3, 1]  # 低/中/高三组，全样本分位数（事后统计口径，报告中注明）

# ========== 升级阶段参数（对应 output/论文/ 四篇，2026-10-22 起） ==========

# ---------- P1: TSMOM 时序动量（Moskowitz-Ooi-Pedersen 2012） ----------
TSMOM_WINDOWS = [63, 126, 252]  # 回看阶梯：约 3/6/12 个月（文献标准窗口是 12 个月）
TSMOM_SKIP = 21                 # AMP 2013 跳月口径：信号再向前跳过最近约 1 个月（0=不跳，MOP 口径）
EWMA_VOL_COM = 60               # EWMA 波动质心（交易日），MOP 式(1)：δ/(1-δ)=60
TSMOM_TARGET_VOL = None         # None = 训练期主力年化波动（与一期一致，不加杠杆）
DM_BEAR_WINDOW = 504            # DM 2016 熊市指标窗口：过去两年累计收益 < 0
DM_BEAR_MEAN_MULT = 0.0         # 熊市态预期收益乘数（DM Table3: α_B≈-α_0 → 恐慌态预期≈0）
TRADE_BAND = 0.1                # 调仓带宽（仓位变化<0.1 不动），控制波动定标的逐日磨损

# ---------- P2: 条件反转（Nagel 2012，流动性提供溢价随波动状态时变） ----------
COND_VOL_LAG = 1                # 波动代理滞后天数（Nagel 用 t-5，单资产日频取 t-1）
COND_GATE_QUANTILE = 0.70       # 门控阈值：训练期波动代理的分位数，超过才持仓
COND_VOL_WEIGHT_CAP = 1.0       # 波动线性权重上限 = POSITION_CAP（权重 = vol_t-1/训练期均值, 截断）

# ---------- P3: 期限价差 carry（AMP 2013 价值维度 · 期货可交易版） ----------
CARRY_FWD_HORIZONS = [1, 5, 21] # carry 因子 IC 检验期限（含约 1 个月）
CARRY_MIN_OI = 100              # 次近月持仓量下限（过滤摘牌前流动性枯竭的僵尸报价，单位：手）
