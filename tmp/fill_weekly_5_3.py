# -*- coding: utf-8 -*-
"""填写 巨鹿周工作总结及计划表 5(3).xlsx 中陈兆祺的部分（9月第4周）
- sheet 名 陈兆琪 → 陈兆祺（纠正拼写，沿用表3起的正确写法）
- A1: XXX → 9
- D4-H4 / D6-H6 本周总结、I4 遇到的问题、D7-D10 下周计划
只改单元格值，不动任何格式。"""
import sys, io, shutil
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
import openpyxl

PATH = r"D:\quant_learning\output\word\巨鹿周工作总结及计划表 5(3).xlsx"
shutil.copy2(PATH, r"D:\quant_learning\tmp\巨鹿周工作总结及计划表 5(3).backup.xlsx")

wb = openpyxl.load_workbook(PATH)
print("sheets before:", wb.sheetnames)

ws = wb['陈兆琪']
ws.title = '陈兆祺'

# A1 标题：XXX → 9（保留原有空格布局）
a1 = ws['A1'].value or ''
ws['A1'] = a1.replace('XXX', '9')

cells = {
    # ---- 本周总结：上午 ----
    'D4': 'tick 级行情清洗管线原型落地：基于上周技术储备备忘实现乱序重组与快照对齐模块，'
          '处理涨跌停与集合竞价时段标记，先以沪深300成分股样本验证聚合正确性',
    'E4': '日频数据层增量更新机制改造：下载脚本支持按交易日增量补齐与断点续传，'
          '重建 PIT 成分面板与基本面对齐缓存，为周度记分板跑批做数据准备',
    'F4': '30 因子记分板周度首跑：全量因子同口径复检（IC/ICIR/t 值/样本外 IC/年化/夏普/回撤/换手/实现 β），'
          '与基线对比定位漂移因子，出具入库/观察/淘汰建议',
    'G4': '配合策略组 Strategy Definition 与回测版本绑定改造：回归因子评估接口在版本切换下的幂等性与缓存一致性，'
          '补齐空因子、极端暴露、停牌成分等边界用例',
    'H4': '本周实证结果回写研究报告，周会结构化汇报，复盘堵点并输出下周任务拆解',
    # ---- 本周总结：下午 ----
    'D6': 'tick 聚合正确性交叉验证：以分钟 bar 校验 tick 合成的 OHLCV 与成交量口径，登记误差清单并修正时区与撤单处理',
    'E6': '高频因子研究预备：设计日内动量、日内波动率、量价冲击等候选因子定义与采样窗口，评估存储与算力需求',
    'F6': 'ML 因子框架高频特征接入实验：以合成分钟特征先行入模，与纯日频特征基线对比样本外 IC 增量',
    'G6': '市场页上线后数据契约对齐：确认因子评估结果在市场观察与回测日频两条数据链路下的口径一致性，避免与实时行情混用',
    'H6': '梳理 tick 管线与高频因子研究路线图，输出技术方案文档评审稿',
    # ---- 遇到的问题 ----
    'I4': '1.tick 级行情接口受数据源积分权限限制，全市场历史 tick 获取受阻，当前以成分股样本分批推进，'
          '需评估权限升级或备用数据源。2.申万行业分类存在历史版本修订，退市与更名证券行业归属回填后仍有漂移，'
          '影响行业中性化口径稳定性，需建立带时间戳的行业版本映射表',
    # ---- 下周计划 ----
    'D7': 'tick 清洗管线扩展至全市场增量运行，产出高频数据资产目录与质量控制报告',
    'D8': '日内高频因子初筛（日内动量/波动率/流动性），纳入记分板统一口径检验',
    'D9': '高频特征全量接入 ML 因子框架，评估样本外 IC 增量与换手成本影响',
    'D10': '多因子策略组合层优化器路线（β·行业·风格暴露约束）方案评审',
}
for coord, text in cells.items():
    ws[coord] = text

wb.save(PATH)
print("sheets after:", wb.sheetnames)
print(f"saved, {len(cells)} cells written")

# 回读验证
wb2 = openpyxl.load_workbook(PATH)
ws2 = wb2['陈兆祺']
print("A1 =", repr(ws2['A1'].value))
for coord in cells:
    v = str(ws2[coord].value or '')
    print(f"{coord}: {v[:42]}... ({len(v)} chars)")
