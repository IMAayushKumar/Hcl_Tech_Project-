-- ============================================================================
-- 05_reconciliation_queries.sql
-- Python vs Oracle SQL Reconciliation Checks
-- ============================================================================

-- Check 1: Sales Row Count, Units Sold, and Net Revenue
SELECT
    'SALES_RECON'                 AS check_name,
    COUNT(*)                      AS sql_row_count,
    SUM(units_sold)               AS sql_total_units,
    ROUND(SUM(net_revenue), 2)    AS sql_total_net_revenue
FROM fact_daily_sales;

-- Check 2: Inventory Row Count, On-Hand Units, Value, and Stock-Outs
SELECT
    'INVENTORY_RECON'                                   AS check_name,
    COUNT(*)                                            AS sql_row_count,
    SUM(i.on_hand_qty)                                  AS sql_total_on_hand,
    ROUND(SUM(i.on_hand_qty * p.unit_cost), 2)          AS sql_inventory_value,
    SUM(CASE WHEN i.on_hand_qty = 0 THEN 1 ELSE 0 END)  AS sql_stockout_count
FROM fact_inventory_snapshots i
JOIN dim_products p ON i.product_id = p.product_id;

-- Check 3: Purchase Order Count and OTIF %
SELECT
    'PO_RECON'                              AS check_name,
    COUNT(*)                                AS sql_row_count,
    ROUND(AVG(actual_lead_time_days), 4)    AS sql_avg_lead_time,
    ROUND(100.0 * AVG(otif_flag), 2)        AS sql_otif_pct
FROM fact_purchase_orders;
