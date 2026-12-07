"""把项目要用的查询结果导出成 CSV，供 Excel 做透视表和图表。"""

import csv
import os
from pathlib import Path

import pymysql

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = BASE_DIR / "excel" / "data"
OUT_DIR.mkdir(parents=True, exist_ok=True)

QUERIES = {
    "monthly_gmv": """
        SELECT DATE_FORMAT(o.order_purchase_timestamp, '%Y-%m') AS month,
               ROUND(SUM(oi.price), 2) AS gmv,
               COUNT(DISTINCT o.order_id) AS order_cnt,
               ROUND(SUM(oi.price) / COUNT(DISTINCT o.order_id), 2) AS aov
        FROM orders o
        JOIN order_items oi ON o.order_id = oi.order_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
          AND o.order_purchase_timestamp >= '2017-01-01'
          AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY month
        ORDER BY month
    """,
    "category_gmv": """
        SELECT ct.product_category_name_english AS category,
               ROUND(SUM(oi.price), 2) AS gmv,
               COUNT(DISTINCT oi.order_id) AS order_cnt
        FROM orders o
        JOIN order_items oi ON o.order_id = oi.order_id
        JOIN products p ON oi.product_id = p.product_id
        JOIN category_translation ct ON p.product_category_name = ct.product_category_name
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
          AND o.order_purchase_timestamp >= '2017-01-01'
          AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY category
        ORDER BY gmv DESC
    """,
    "new_old_monthly": """
        SELECT DATE_FORMAT(o.order_purchase_timestamp, '%Y-%m') AS month,
               CASE WHEN o.order_purchase_timestamp = f.first_order
                    THEN 'new' ELSE 'old' END AS customer_type,
               COUNT(DISTINCT o.order_id) AS order_cnt
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        JOIN (
            SELECT c2.customer_unique_id, MIN(o2.order_purchase_timestamp) AS first_order
            FROM orders o2
            JOIN customers c2 ON o2.customer_id = c2.customer_id
            WHERE o2.order_status NOT IN ('canceled', 'unavailable')
            GROUP BY c2.customer_unique_id
        ) f ON c.customer_unique_id = f.customer_unique_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
          AND o.order_purchase_timestamp >= '2017-01-01'
          AND o.order_purchase_timestamp < '2018-09-01'
        GROUP BY month, customer_type
        ORDER BY month, customer_type
    """,
    "delivery_review": """
        SELECT CASE
                 WHEN DATEDIFF(o.order_delivered_customer_date, o.order_purchase_timestamp) <= 3 THEN '0-3天'
                 WHEN DATEDIFF(o.order_delivered_customer_date, o.order_purchase_timestamp) <= 7 THEN '4-7天'
                 WHEN DATEDIFF(o.order_delivered_customer_date, o.order_purchase_timestamp) <= 14 THEN '8-14天'
                 ELSE '15天+'
               END AS delivery_bucket,
               COUNT(DISTINCT o.order_id) AS orders,
               ROUND(AVG(r.review_score), 2) AS avg_score,
               ROUND(SUM(r.review_score <= 2) / COUNT(*) * 100, 2) AS bad_review_pct
        FROM orders o
        JOIN (
            SELECT order_id, AVG(review_score) AS review_score
            FROM order_reviews
            GROUP BY order_id
        ) r ON o.order_id = r.order_id
        WHERE o.order_status = 'delivered'
          AND o.order_delivered_customer_date IS NOT NULL
        GROUP BY delivery_bucket
        ORDER BY FIELD(delivery_bucket, '0-3天', '4-7天', '8-14天', '15天+')
    """,
    "rfm_raw": """
        SELECT c.customer_unique_id,
               DATEDIFF('2018-10-18', MAX(o.order_purchase_timestamp)) AS recency_days,
               COUNT(DISTINCT o.order_id) AS frequency,
               ROUND(SUM(oi.price), 2) AS monetary
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        JOIN order_items oi ON o.order_id = oi.order_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
        GROUP BY c.customer_unique_id
    """,
}


def main():
    password = os.environ.get("MYSQL_PWD") or ""
    conn = pymysql.connect(
        host="127.0.0.1", port=3306, user="root", password=password,
        database="olist", charset="utf8mb4",
    )
    with conn.cursor() as cur:
        for name, sql in QUERIES.items():
            cur.execute(sql)
            rows = cur.fetchall()
            headers = [d[0] for d in cur.description]
            path = OUT_DIR / f"{name}.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                writer.writerows(rows)
            print(f"{name:<18} {len(rows):>6} 行 -> {path.name}")
    conn.close()


if __name__ == "__main__":
    main()
