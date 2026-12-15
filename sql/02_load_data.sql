-- ============================================================================
-- 02_load_data.sql
-- Bulk Loading Instructions & Sample Inserts for Oracle Database
-- ============================================================================
-- Option A: Load cleaned CSVs from data/processed/ using SQL*Loader (sqlldr)
--   1. dim_warehouses.csv          -> dim_warehouses
--   2. dim_suppliers.csv           -> dim_suppliers
--   3. dim_products.csv            -> dim_products
--   4. fact_inventory_snapshots.csv -> fact_inventory_snapshots
--   5. fact_daily_sales.csv        -> fact_daily_sales
--   6. fact_purchase_orders.csv    -> fact_purchase_orders
--
-- Example SQL*Loader control file (load_sales.ctl):
--   OPTIONS (SKIP=1)
--   LOAD DATA INFILE 'data/processed/fact_daily_sales.csv'
--   INTO TABLE fact_daily_sales
--   FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
--   (sale_id, sale_date DATE "YYYY-MM-DD", product_id, warehouse_id,
--    units_sold, unit_price, discount_pct, customer_segment, channel,
--    gross_revenue, net_revenue, sale_year_month)
--
-- Option B: Use Oracle SQL Developer "Import Data..." wizard on each table
-- in data/processed/ in parent-before-child order (dimensions first, then facts).

-- Sample Verification Inserts (for smoke testing schema constraints)
INSERT INTO dim_warehouses (warehouse_id, warehouse_name, region, city, capacity_units)
VALUES ('WH-N01', 'North Central Hub', 'North', 'Delhi NCR', 120000);

INSERT INTO dim_suppliers (supplier_id, supplier_name, region, city, avg_lead_time_days, lead_time_std_days, reliability_score)
VALUES ('SUP-001', 'Apex Supply Co 01', 'North', 'Gurugram', 7, 1.50, 0.940);

COMMIT;
