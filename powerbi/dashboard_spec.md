# Power BI Dashboard Specification & Build Guide

> **Environment Note**: Power BI Desktop is not installed in this CLI environment, so a binary `.pbix` file is not generated here. All cleaned star-schema CSVs (`data/processed/`), DAX measures (`dax_measures.dax`), Power Query M scripts (`power_query_m.pq`), and the JSON theme (`theme.json`) are provided so you can assemble and save `Inventory_StockOut_Dashboard.pbix` in Power BI Desktop in under 10 minutes.

## 1. Star-Schema Data Model Relationships

- `dim_products[product_id]` (1) -> `(*) fact_daily_sales[product_id]`
- `dim_products[product_id]` (1) -> `(*) mart_inventory_rop[product_id]`
- `dim_warehouses[warehouse_id]` (1) -> `(*) fact_daily_sales[warehouse_id]`
- `dim_warehouses[warehouse_id]` (1) -> `(*) mart_inventory_rop[warehouse_id]`
- `dim_suppliers[supplier_id]` (1) -> `(*) fact_purchase_orders[supplier_id]`
- `DimDate[Date]` (1) -> `(*) fact_daily_sales[sale_date]`

## 2. Dashboard Pages & Visuals

### Page 1: Executive Inventory Overview
- **KPI Cards (Top Row)**: `Total Inventory Value`, `Stock Out Count`, `Below ROP Count`, `Avg Stock Cover Days`, `Daily Revenue at Risk`, `Dead Stock Capital`
- **Visuals**:
  - Donut Chart: SKU-Warehouse Count by `stock_status`
  - Clustered Bar + Line: `annual_net_revenue` vs `Below ROP Count` by `category` (drill-down: `category` -> `sub_category` -> `product_name`)
  - Regional Map / Bar: `Total Inventory Value` and `Stock Out Count` by `region`
- **Slicers**: `region`, `category`, `abc_class`, `stock_status`

### Page 2: Stock-Out & Reorder Action Center
- **Action Table**: `product_id`, `product_name`, `warehouse_id`, `on_hand_qty`, `reorder_point`, `safety_stock`, `stock_cover_days`, `stock_status`, `suggested_order_qty`, `daily_revenue_at_risk` (conditional formatting on `stock_status`)
- **Tooltip Page**: Hovering over any SKU shows `avg_daily_demand`, `effective_lead_time_days`, `eoq`, and `supplier_name`.

### Page 3: Regional Warehouse & Supplier Performance
- **Clustered Bar**: `Supplier OTIF %` by `supplier_name`
- **Scatter Plot**: `Avg Actual Lead Time (Days)` vs `Stock Out Count` by `supplier_id`
- **Matrix**: `warehouse_id` x `category` showing `Avg Stock Cover Days` and `Total Inventory Value`

### Page 4: Sales & Demand Trends
- **Line Chart**: `Total Net Revenue` and `Previous Month Revenue` by `DimDate[YearMonth]` (drill-down: `Quarter` -> `MonthName` -> `Date`)
- **Top 10 Bar Chart**: Top 10 Products by `Total Net Revenue`
- **Donut / Bar**: `Total Net Revenue` by `customer_segment` and `channel`
