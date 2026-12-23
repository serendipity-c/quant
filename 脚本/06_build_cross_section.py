import tushare as ts
import pandas as pd
from scipy.stats import spearmanr

# ==========================
# 1. 初始化
# ==========================

TOKEN = "74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a"

ts.set_token(TOKEN)
pro = ts.pro_api()

# ==========================
# 2. 获取HS300股票池
# ==========================

hs300 = pro.index_weight(
    index_code="000300.SH",
    start_date="20241201",
    end_date="20241231"
)

codes = hs300["con_code"].tolist()

# 先用300只测试
test_codes = codes[:300]

print(f"股票数量: {len(test_codes)}")

# ==========================
# 3. 下载数据
# ==========================

all_data = []

for code in test_codes:

    print(f"下载: {code}")

    try:

        df = pro.daily(
            ts_code=code,
            start_date="20230101",
            end_date="20241231"
        )

        if df.empty:
            continue

        df["stock"] = code

        all_data.append(df)

    except Exception as e:

        print(f"{code} 失败: {e}")

# ==========================
# 4. 合并数据
# ==========================

final_df = pd.concat(
    all_data,
    ignore_index=True
)

print("原始数据规模:", final_df.shape)

# ==========================
# 5. 排序
# ==========================

final_df = final_df.sort_values(
    ["stock", "trade_date"]
)

final_df = final_df.reset_index(
    drop=True
)

# ==========================
# 6. 构造因子
# ==========================

final_df["momentum20"] = (

    final_df
    .groupby("stock")["close"]
    .transform(
        lambda x:
        x / x.shift(20) - 1
    )
)

# ==========================
# 7. 构造Label
# ==========================

final_df["future_return5"] = (

    final_df
    .groupby("stock")["close"]
    .transform(
        lambda x:
        x.shift(-5) / x - 1
    )
)

# ==========================
# 8. 研究样本
# ==========================

factor_df = final_df[
    [
        "stock",
        "trade_date",
        "momentum20",
        "future_return5"
    ]
].dropna()

print("研究样本规模:", factor_df.shape)

# ==========================
# 9. Daily Rank IC
# ==========================

daily_ic = []

for date, group in factor_df.groupby("trade_date"):

    # 至少10只股票再计算
    if len(group) < 10:
        continue

    ic, _ = spearmanr(
        group["momentum20"],
        group["future_return5"]
    )

    daily_ic.append(
        {
            "date": date,
            "ic": ic
        }
    )

# ==========================
# 10. IC统计
# ==========================

ic_df = pd.DataFrame(daily_ic)

mean_ic = ic_df["ic"].mean()

ic_std = ic_df["ic"].std()

icir = mean_ic / ic_std

print("\n========================")
print("Cross Section Result")
print("========================")

print(f"Mean IC : {mean_ic:.6f}")
print(f"IC Std  : {ic_std:.6f}")
print(f"ICIR    : {icir:.6f}")

# ==========================
# 11. 保存结果
# ==========================

ic_df.to_csv(
    "daily_ic.csv",
    index=False
)

factor_df.to_csv(
    "factor_dataset.csv",
    index=False
)

print("\n结果已保存")
