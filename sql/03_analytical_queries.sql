-- ============================================================================
-- 03_analytical_queries.sql
-- Core Oracle SQL Analytical Queries for Inventory & Stock-Out Analysis
-- ============================================================================

-- 1. Total Revenue, Units Sold, and Gross vs Net Revenue
SELECT
    COUNT(*)                         AS total_transactions,
    SUM(units_sold)                  AS total_units_sold,
    ROUND(SUM(gross_revenue), 2)     AS total_gross_revenue,
    ROUND(SUM(net_revenue), 2)       AS total_net_revenue,
    ROUND(AVG(net_revenue), 2)       AS avg_order_value
FROM fact_daily_sales;

-- 2. Total On-Hand Inventory Value & Stock-Out Snapshot
SELECT
    COUNT(*)                                                                AS sku_warehouse_pairs,
    SUM(i.on_hand_qty)                                                      AS total_on_hand_units,
    ROUND(SUM(i.on_hand_qty * p.unit_cost), 2)                              AS total_inventory_value,
    SUM(CASE WHEN i.on_hand_qty = 0 THEN 1 ELSE 0 END)                      AS stockout_count,
    ROUND(100.0 * SUM(CASE WHEN i.on_hand_qty = 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS stockout_rate_pct
FROM fact_inventory_snapshots i
JOIN dim_products p ON i.product_id = p.product_id;

-- 3. Monthly Revenue & Units Growth (LAG Window Function)
WITH monthly_sales AS (
    SELECT
        sale_year_month,
        COUNT(*)                 AS order_count,
        SUM(units_sold)          AS total_units,
        ROUND(SUM(net_revenue), 2) AS monthly_revenue
    FROM fact_daily_sales
    GROUP BY sale_year_month
)
SELECT
    sale_year_month,
    order_count,
    total_units,
    monthly_revenue,
    LAG(monthly_revenue) OVER (ORDER BY sale_year_month) AS prev_month_revenue,
    ROUND(
        100.0 * (monthly_revenue - LAG(monthly_revenue) OVER (ORDER BY sale_year_month))
        / NULLIF(LAG(monthly_revenue) OVER (ORDER BY sale_year_month), 0),
        2
    ) AS mom_growth_pct
FROM monthly_sales
ORDER BY sale_year_month;

-- 4. Regional Warehouse Rankings by Inventory Value & Stock-Outs
SELECT
    w.warehouse_id,
    w.warehouse_name,
    w.region,
    SUM(i.on_hand_qty)                                  AS total_units,
    ROUND(SUM(i.on_hand_qty * p.unit_cost), 2)          AS inventory_value,
    SUM(CASE WHEN i.on_hand_qty = 0 THEN 1 ELSE 0 END)  AS stockout_skus,
    RANK() OVER (ORDER BY SUM(i.on_hand_qty * p.unit_cost) DESC) AS value_rank
FROM fact_inventory_snapshots i
JOIN dim_warehouses w ON i.warehouse_id = w.warehouse_id
JOIN dim_products p   ON i.product_id   = p.product_id
GROUP BY w.warehouse_id, w.warehouse_name, w.region
ORDER BY value_rank;

-- 5. Category Performance & Stock-Out Exposure
WITH cat_sales AS (
    SELECT
        p.category,
        SUM(s.units_sold)          AS units_sold,
        ROUND(SUM(s.net_revenue), 2) AS net_revenue
    FROM fact_daily_sales s
    JOIN dim_products p ON s.product_id = p.product_id
    GROUP BY p.category
),
cat_inv AS (
    SELECT
        p.category,
        ROUND(SUM(i.on_hand_qty * p.unit_cost), 2)          AS inventory_value,
        SUM(CASE WHEN i.on_hand_qty = 0 THEN 1 ELSE 0 END)  AS stockout_pairs
    FROM fact_inventory_snapshots i
    JOIN dim_products p ON i.product_id = p.product_id
    GROUP BY p.category
)
SELECT
    cs.category,
    cs.units_sold,
    cs.net_revenue,
    ci.inventory_value,
    ci.stockout_pairs
FROM cat_sales cs
JOIN cat_inv ci ON cs.category = ci.category
ORDER BY cs.net_revenue DESC;

-- 6. Top 10 Products by Annual Net Revenue
SELECT
    p.product_id,
    p.product_name,
    p.category,
    SUM(s.units_sold)          AS total_units_sold,
    ROUND(SUM(s.net_revenue), 2) AS total_net_revenue,
    DENSE_RANK() OVER (ORDER BY SUM(s.net_revenue) DESC) AS revenue_rank
FROM fact_daily_sales s
JOIN dim_products p ON s.product_id = p.product_id
GROUP BY p.product_id, p.product_name, p.category
ORDER BY revenue_rank
FETCH FIRST 10 ROWS ONLY;

-- 7. Zero-Sales / Dead Stock Identification (Products with 0 Annual Sales)
SELECT
    p.product_id,
    p.product_name,
    p.category,
    i.warehouse_id,
    i.on_hand_qty,
    ROUND(i.on_hand_qty * p.unit_cost, 2) AS tied_up_capital
FROM fact_inventory_snapshots i
JOIN dim_products p ON i.product_id = p.product_id
LEFT JOIN (
    SELECT DISTINCT product_id, warehouse_id
    FROM fact_daily_sales
) s ON i.product_id = s.product_id AND i.warehouse_id = s.warehouse_id
WHERE s.product_id IS NULL
  AND i.on_hand_qty > 0
ORDER BY tied_up_capital DESC;

-- 8. Customer Segment Revenue Contribution
SELECT
    customer_segment,
    COUNT(*)                     AS transactions,
    SUM(units_sold)              AS total_units,
    ROUND(SUM(net_revenue), 2)   AS net_revenue,
    ROUND(100.0 * RATIO_TO_REPORT(SUM(net_revenue)) OVER (), 2) AS revenue_share_pct
FROM fact_daily_sales
GROUP BY customer_segment
ORDER BY net_revenue DESC;

-- 9. Quarterly Sales & Demand Comparison
SELECT
    TO_CHAR(sale_date, 'YYYY-"Q"Q') AS sales_quarter,
    COUNT(*)                        AS transactions,
    SUM(units_sold)                 AS total_units,
    ROUND(SUM(net_revenue), 2)      AS net_revenue
FROM fact_daily_sales
GROUP BY TO_CHAR(sale_date, 'YYYY-"Q"Q')
ORDER BY sales_quarter;

-- 10. Supplier Lead-Time Variance & OTIF Scorecard
SELECT
    sup.supplier_id,
    sup.supplier_name,
    COUNT(po.po_id)                                  AS total_pos,
    ROUND(AVG(po.actual_lead_time_days), 2)          AS avg_actual_lt_days,
    ROUND(AVG(po.lead_time_variance_days), 2)        AS avg_lt_variance_days,
    ROUND(100.0 * AVG(po.otif_flag), 2)              AS otif_pct,
    RANK() OVER (ORDER BY AVG(po.otif_flag) DESC)    AS otif_rank
FROM fact_purchase_orders po
JOIN dim_suppliers sup ON po.supplier_id = sup.supplier_id
GROUP BY sup.supplier_id, sup.supplier_name
HAVING COUNT(po.po_id) >= 5
ORDER BY otif_rank;
