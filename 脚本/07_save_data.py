import tushare as ts
import pandas as pd

# ==========================
# 初始化
# ==========================

TOKEN = "74cb697ed37307986fb8cfac37350915975096482e8e8b7e59ae0f2a"

ts.set_token(TOKEN)
pro = ts.pro_api()

# ==========================
# 获取HS300股票池
# ==========================

hs300 = pro.index_weight(
    index_code="000300.SH",
    start_date="20241201",
    end_date="20241231"
)

codes = hs300["con_code"].tolist()

# 正式版直接300只
test_codes = codes[:300]

all_data = []

for i, code in enumerate(test_codes):

    print(f"[{i+1}/{len(test_codes)}] 下载 {code}")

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
# 合并
# ==========================

final_df = pd.concat(
    all_data,
    ignore_index=True
)

print("数据规模:", final_df.shape)

# ==========================
# 保存
# ==========================

final_df.to_csv(
    "hs300_raw.csv",
    index=False,
    encoding="utf-8-sig"
)

print("保存完成: hs300_raw.csv")