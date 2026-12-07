"""
把 Olist 的 6 个 CSV 导入本机 MySQL（5.7）。

用法（在项目根目录打开终端）：
    python scripts/load_olist.py

脚本会提示输入 MySQL root 密码。也可以先设置环境变量 MYSQL_PWD 再运行。
注意：会 DROP 并重建 olist 库里的 6 张原始表；你自己的分析请写在 sql/ 下的 .sql 文件里。
"""

import csv
import getpass
import os
import sys
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pymysql

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "raw" / "olist"
DB_NAME = "olist"

TABLES = {
    "customers": {
        "file": "olist_customers_dataset.csv",
        "columns": [
            "customer_id", "customer_unique_id", "customer_zip_code_prefix",
            "customer_city", "customer_state",
        ],
        "ddl": """
            CREATE TABLE customers (
                customer_id VARCHAR(32) NOT NULL,
                customer_unique_id VARCHAR(32) NOT NULL,
                customer_zip_code_prefix INT,
                customer_city VARCHAR(64),
                customer_state CHAR(2),
                PRIMARY KEY (customer_id),
                KEY idx_customer_unique (customer_unique_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """,
    },
    "orders": {
        "file": "olist_orders_dataset.csv",
        "columns": [
            "order_id", "customer_id", "order_status", "order_purchase_timestamp",
            "order_approved_at", "order_delivered_carrier_date",
            "order_delivered_customer_date", "order_estimated_delivery_date",
        ],
        "ddl": """
            CREATE TABLE orders (
                order_id VARCHAR(32) NOT NULL,
                customer_id VARCHAR(32) NOT NULL,
                order_status VARCHAR(20),
                order_purchase_timestamp DATETIME,
                order_approved_at DATETIME,
                order_delivered_carrier_date DATETIME,
                order_delivered_customer_date DATETIME,
                order_estimated_delivery_date DATETIME,
                PRIMARY KEY (order_id),
                KEY idx_orders_customer (customer_id),
                KEY idx_orders_purchase (order_purchase_timestamp)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """,
    },
    "order_items": {
        "file": "olist_order_items_dataset.csv",
        "columns": [
            "order_id", "order_item_id", "product_id", "seller_id",
            "shipping_limit_date", "price", "freight_value",
        ],
        "ddl": """
            CREATE TABLE order_items (
                order_id VARCHAR(32) NOT NULL,
                order_item_id INT NOT NULL,
                product_id VARCHAR(32) NOT NULL,
                seller_id VARCHAR(32),
                shipping_limit_date DATETIME,
                price DECIMAL(10,2),
                freight_value DECIMAL(10,2),
                PRIMARY KEY (order_id, order_item_id),
                KEY idx_items_product (product_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """,
    },
    "products": {
        "file": "olist_products_dataset.csv",
        "columns": [
            "product_id", "product_category_name", "product_name_lenght",
            "product_description_lenght", "product_photos_qty", "product_weight_g",
            "product_length_cm", "product_height_cm", "product_width_cm",
        ],
        "ddl": """
            CREATE TABLE products (
                product_id VARCHAR(32) NOT NULL,
                product_category_name VARCHAR(64),
                product_name_lenght INT,
                product_description_lenght INT,
                product_photos_qty INT,
                product_weight_g INT,
                product_length_cm INT,
                product_height_cm INT,
                product_width_cm INT,
                PRIMARY KEY (product_id),
                KEY idx_products_category (product_category_name)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """,
    },
    "category_translation": {
        "file": "product_category_name_translation.csv",
        "columns": ["product_category_name", "product_category_name_english"],
        "ddl": """
            CREATE TABLE category_translation (
                product_category_name VARCHAR(64) NOT NULL,
                product_category_name_english VARCHAR(64),
                PRIMARY KEY (product_category_name)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """,
    },
    "order_reviews": {
        "file": "olist_order_reviews_dataset.csv",
        "columns": [
            "review_id", "order_id", "review_score", "review_comment_title",
            "review_comment_message", "review_creation_date", "review_answer_timestamp",
        ],
        "ddl": """
            CREATE TABLE order_reviews (
                review_id VARCHAR(32),
                order_id VARCHAR(32),
                review_score INT,
                review_comment_title TEXT,
                review_comment_message TEXT,
                review_creation_date DATETIME,
                review_answer_timestamp DATETIME,
                KEY idx_reviews_order (order_id),
                KEY idx_reviews_id (review_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """,
    },
}

INT_COLUMNS = {
    "customer_zip_code_prefix", "order_item_id", "product_name_lenght",
    "product_description_lenght", "product_photos_qty", "product_weight_g",
    "product_length_cm", "product_height_cm", "product_width_cm", "review_score",
}
DECIMAL_COLUMNS = {"price", "freight_value"}
DATETIME_COLUMNS = {
    "order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
    "order_delivered_customer_date", "order_estimated_delivery_date",
    "shipping_limit_date", "review_creation_date", "review_answer_timestamp",
}


def clean(value):
    if value is None:
        return None
    value = value.strip()
    return value or None


def convert(column, value):
    value = clean(value)
    if value is None:
        return None
    if column in INT_COLUMNS:
        return int(float(value))
    if column in DECIMAL_COLUMNS:
        return Decimal(value)
    if column in DATETIME_COLUMNS:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    return value


def load_table(conn, name, spec):
    path = DATA_DIR / spec["file"]
    if not path.exists():
        raise FileNotFoundError(f"找不到数据文件：{path}")

    columns = spec["columns"]
    placeholders = ", ".join(["%s"] * len(columns))
    insert_sql = f"INSERT INTO {name} ({', '.join(columns)}) VALUES ({placeholders})"

    started = time.time()
    total = 0
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in columns if c not in reader.fieldnames]
        if missing:
            raise ValueError(f"{path.name} 缺少列：{missing}；实际列：{reader.fieldnames}")

        batch = []
        with conn.cursor() as cur:
            for row in reader:
                batch.append([convert(c, row.get(c)) for c in columns])
                if len(batch) >= 1000:
                    cur.executemany(insert_sql, batch)
                    total += len(batch)
                    batch.clear()
            if batch:
                cur.executemany(insert_sql, batch)
                total += len(batch)
        conn.commit()

    print(f"  {name:<20} {total:>7} 行  {time.time() - started:.1f}s")
    return total


def main():
    for spec in TABLES.values():
        if not (DATA_DIR / spec["file"]).exists():
            sys.exit(f"数据目录不完整，缺少 {spec['file']}。请先确认 data/raw/olist/ 下有 6 个 CSV。")

    password = os.environ.get("MYSQL_PWD") or getpass.getpass("MySQL root 密码: ")

    try:
        conn = pymysql.connect(
            host="127.0.0.1", port=3306, user="root", password=password,
            charset="utf8mb4", autocommit=False,
        )
    except pymysql.err.OperationalError as e:
        code = e.args[0] if e.args else None
        if code == 1045:
            sys.exit("密码不对（1045）。重新运行，输入正确的 root 密码。")
        if code == 2003:
            sys.exit("连不上 MySQL（2003）。检查服务是否启动：sc query MySQL57")
        raise

    print("已连接 MySQL，开始建库建表……")
    with conn.cursor() as cur:
        cur.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci")
        cur.execute(f"USE {DB_NAME}")
        for name, spec in TABLES.items():
            cur.execute(f"DROP TABLE IF EXISTS {name}")
            cur.execute(spec["ddl"])
    conn.commit()

    print("开始导入：")
    for name, spec in TABLES.items():
        load_table(conn, name, spec)

    with conn.cursor() as cur:
        cur.execute(f"USE {DB_NAME}")
        print("\n核对行数：")
        for name in TABLES:
            cur.execute(f"SELECT COUNT(*) FROM {name}")
            print(f"  {name:<20} {cur.fetchone()[0]:>7}")

    conn.close()
    print("\n完成。数据库名：olist")


if __name__ == "__main__":
    main()
