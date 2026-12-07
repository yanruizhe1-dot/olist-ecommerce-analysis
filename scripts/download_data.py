"""下载 Olist 的 6 个 CSV 到 data/raw/olist/。

数据来源：Kaggle Brazilian E-Commerce Public Dataset by Olist
（https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce）。
脚本使用 GitHub 镜像加速；如果镜像失效，请从 Kaggle 手动下载后放到同一目录。
"""

import urllib.request
from pathlib import Path

FILES = [
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_products_dataset.csv",
    "product_category_name_translation.csv",
    "olist_order_reviews_dataset.csv",
]

MIRRORS = [
    "https://gcore.jsdelivr.net/gh/jrdegbe/olist-ML@main",
    "https://gh-proxy.com/https://raw.githubusercontent.com/jrdegbe/olist-ML/main",
]

DEST = Path(__file__).resolve().parent.parent / "data" / "raw" / "olist"


def download(name: str) -> None:
    target = DEST / name
    if target.exists() and target.stat().st_size > 0:
        print(f"skip {name} ({target.stat().st_size} bytes)")
        return

    last_error = None
    for base in MIRRORS:
        url = f"{base}/{name}"
        try:
            print(f"downloading {name} ...")
            urllib.request.urlretrieve(url, target)
            print(f"  ok {target.stat().st_size} bytes")
            return
        except Exception as exc:
            last_error = exc
            print(f"  failed: {exc}")
    raise RuntimeError(f"无法下载 {name}，请从 Kaggle 手动下载。最后错误：{last_error}")


def main() -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        download(name)
    print(f"done -> {DEST}")


if __name__ == "__main__":
    main()
