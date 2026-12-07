# Olist 电商经营分析与用户运营策略

用 SQL + Excel 对 Olist 巴西电商约 10 万笔订单做经营分析，回答三个问题：

1. 大盘增长由什么驱动？
2. 用户复购和分层情况如何？
3. 配送体验与差评是什么关系？

> 公开数据集的模拟分析，不是真实业务；结论为分析建议，不代表实际业务结果。

## 核心发现

- **增长由订单量驱动**：GMV 2017-01 12.0 万 → 2018-04 99.4 万（8.3 倍），订单 787 → 6,919（8.8 倍），客单价 152.6 → 143.6，几乎没有提升。
- **复购率 3.04%**：94,983 个客户中只有 2,887 人复购；高价值客户 4,305 人（4.53%），贡献 12.82% GMV。
- **配送 15 天是差评拐点**：15 天+ 差评率 23.69%，是 0-3 天（7.03%）的 3.4 倍；15 天+ 订单占 28.70%。

## 看板截图

![月度 GMV、订单数与客单价](images/trend.png)

![RFM 分层：人数占比 vs GMV占比](images/rfm.png)

![配送时长与差评率](images/delivery.png)

## 项目结构

```
.
├── sql/
│   ├── schema.sql          # 建库建表
│   └── project.sql         # 数据检查 + 8 组分析查询
├── scripts/
│   ├── download_data.py    # 下载 Olist CSV
│   ├── load_olist.py       # 导入 MySQL
│   └── export_csv.py       # 导出 Excel 用 CSV
├── excel/
│   ├── analysis.xlsx       # 分析看板
│   └── data/               # 导出的 CSV
├── images/                 # 看板截图
├── reports/
│   └── report.md           # 一页纸报告
├── 面试/
│   ├── 讲稿.md             # 10 分钟项目口述
│   └── 简历素材.md          # 项目 bullet + 技能栏
└── README.md
```

## 工具

- MySQL 5.7
- Microsoft Excel（透视表、SUMIFS/COUNTIFS、XLOOKUP、GETPIVOTDATA）
- Python 3（pymysql；仅用于导入/导出）

## 复现

1. 安装依赖：`pip install -r requirements.txt`
2. 下载数据：`python scripts/download_data.py`
3. 导入 MySQL：`python scripts/load_olist.py`
4. 跑分析：`mysql -u root -p olist < sql/project.sql`
5. 打开 `excel/analysis.xlsx` 看看板；`reports/report.md` 是一页纸报告。

## 数据来源

Kaggle: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)（约 10 万订单，2016-09 至 2018-10）。

## 口径说明

- GMV = `SUM(order_items.price)`，不含运费；
- 有效订单排除 `canceled` / `unavailable`；
- 客户用 `customer_unique_id`（不是订单级 `customer_id`）；
- 复购率分母为有下单的客户数；
- RFM 快照日 2018-10-18；
- 品类分析排除未分类商品（约 1.37% GMV）。

## 局限

- 观察数据，无随机对照，不能证明因果；
- 巴西市场，与国内电商有差异；
- 缺少流量/曝光数据，无法做转化漏斗；
- RFM 仅使用交易行为，未考虑品类、促销、季节。
