-- ============================================================
-- Olist 电商经营分析 · 核心 SQL
-- 数据库：MySQL 5.7
-- 说明：所有查询均基于 olist 库的 6 张原始表
-- ============================================================

USE olist;

-- ---------- 0. 数据质量检查 ----------

-- 0.1 行数
SELECT 'orders' AS table_name, COUNT(*) AS rows FROM orders
UNION ALL SELECT 'order_items', COUNT(*) FROM order_items
UNION ALL SELECT 'customers', COUNT(*) FROM customers
UNION ALL SELECT 'products', COUNT(*) FROM products
UNION ALL SELECT 'category_translation', COUNT(*) FROM category_translation
UNION ALL SELECT 'order_reviews', COUNT(*) FROM order_reviews;

-- 0.2 主键重复
SELECT order_id, COUNT(*) AS cnt FROM orders GROUP BY order_id HAVING cnt > 1;
SELECT order_id, order_item_id, COUNT(*) AS cnt FROM order_items GROUP BY order_id, order_item_id HAVING cnt > 1;

-- 0.3 customer_id vs customer_unique_id
SELECT COUNT(*) AS customer_rows,
       COUNT(DISTINCT customer_unique_id) AS unique_customers
FROM customers;

-- 0.4 空品类
SELECT COUNT(*) AS products_without_category
FROM products
WHERE product_category_name IS NULL;

-- 0.5 JOIN 放大检查：orders 是 1 行/订单，order_items 是 1 行/商品
SELECT COUNT(*) AS order_rows FROM orders;
SELECT COUNT(*) AS order_item_rows FROM order_items;

-- ---------- 1. 月度大盘 ----------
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
ORDER BY month;

-- ---------- 2. 品类 Top 10 ----------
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
LIMIT 10;

-- ---------- 3. 新老客结构 ----------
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
ORDER BY month, customer_type;

-- ---------- 4. 复购率 ----------
SELECT COUNT(*) AS total_customers,
       SUM(order_count >= 2) AS repeat_customers,
       ROUND(SUM(order_count >= 2) / COUNT(*) * 100, 2) AS repeat_rate_pct
FROM (
    SELECT c.customer_unique_id, COUNT(*) AS order_count
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY c.customer_unique_id
) t;

-- ---------- 5. 月度 cohort 留存 ----------
SELECT r.cohort_month,
       r.month_offset,
       r.active_customers,
       s.cohort_size,
       ROUND(r.active_customers / s.cohort_size * 100, 2) AS retention_pct
FROM (
    SELECT f.cohort_month,
           (YEAR(m.order_date) * 12 + MONTH(m.order_date))
           - (YEAR(f.first_order) * 12 + MONTH(f.first_order)) AS month_offset,
           COUNT(DISTINCT m.customer_unique_id) AS active_customers
    FROM (
        SELECT c.customer_unique_id,
               MIN(o.order_purchase_timestamp) AS first_order,
               DATE_FORMAT(MIN(o.order_purchase_timestamp), '%Y-%m') AS cohort_month
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
        GROUP BY c.customer_unique_id
    ) f
    JOIN (
        SELECT c.customer_unique_id,
               MIN(o.order_purchase_timestamp) AS order_date
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
        GROUP BY c.customer_unique_id, DATE(o.order_purchase_timestamp)
    ) m ON f.customer_unique_id = m.customer_unique_id
    GROUP BY f.cohort_month, month_offset
) r
JOIN (
    SELECT cohort_month, COUNT(*) AS cohort_size
    FROM (
        SELECT c.customer_unique_id,
               DATE_FORMAT(MIN(o.order_purchase_timestamp), '%Y-%m') AS cohort_month
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
        GROUP BY c.customer_unique_id
    ) x
    GROUP BY cohort_month
) s ON r.cohort_month = s.cohort_month
WHERE r.cohort_month BETWEEN '2017-01' AND '2018-03'
  AND r.month_offset BETWEEN 0 AND 6
ORDER BY r.cohort_month, r.month_offset;

-- ---------- 6. 配送体验与差评 ----------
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
ORDER BY FIELD(delivery_bucket, '0-3天', '4-7天', '8-14天', '15天+');

-- ---------- 7. RFM 原始值（客户级） ----------
SELECT c.customer_unique_id,
       DATEDIFF('2018-10-18', MAX(o.order_purchase_timestamp)) AS recency_days,
       COUNT(DISTINCT o.order_id) AS frequency,
       ROUND(SUM(oi.price), 2) AS monetary
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
WHERE o.order_status NOT IN ('canceled', 'unavailable')
GROUP BY c.customer_unique_id;

-- ---------- 8. 窗口函数示例（MySQL 8+ / LeetCode；5.7 不支持） ----------
-- 8.1 每个品类 GMV 前 3 的商品
-- SELECT * FROM (
--   SELECT ct.product_category_name_english AS category,
--          oi.product_id,
--          SUM(oi.price) AS gmv,
--          ROW_NUMBER() OVER (PARTITION BY ct.product_category_name_english ORDER BY SUM(oi.price) DESC) AS rn
--   FROM order_items oi
--   JOIN products p ON oi.product_id = p.product_id
--   JOIN category_translation ct ON p.product_category_name = ct.product_category_name
--   GROUP BY category, oi.product_id
-- ) t WHERE rn <= 3;

-- 8.2 每月 GMV 环比
-- SELECT month, gmv,
--        LAG(gmv) OVER (ORDER BY month) AS prev_gmv,
--        ROUND((gmv - LAG(gmv) OVER (ORDER BY month)) / LAG(gmv) OVER (ORDER BY month) * 100, 2) AS mom_pct
-- FROM ( ... 月度 GMV ... ) m;
