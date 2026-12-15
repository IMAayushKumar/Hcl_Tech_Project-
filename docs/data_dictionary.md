# Data Dictionary & Lineage

## 1. Dataset Source & Limitations
- **Source**: Deterministic synthetic dataset generated via `src/ingestion/generate_synthetic_data.py` (`seed=42`) covering 2025-01-01 to 2025-12-31.
- **Why Synthetic**: Ensures complete multi-table referential integrity across sales, inventory snapshots, and purchase-order lead times while injecting realistic anomalies (negative stock, duplicate IDs, null values, mixed date formats, and 6 zero-sales SKUs).
- **Limitations**: Findings reflect the synthetic model parameters rather than a live enterprise ERP system.

## 2. Data Lineage
1. `data/raw/*.csv` -> Loaded & schema-checked by `src/ingestion/loader.py`
2. Profiled for anomalies by `src/cleaning/validator.py`
3. Cleaned, deduplicated, & standardized by `src/cleaning/cleaner.py` -> Anomalies exported to `data/processed/quarantined_records.csv`
4. ROP, Safety Stock, EOQ, Stock Cover Days, & ABC computed by `src/analytics/rop_calculator.py` -> `data/processed/mart_inventory_rop.csv`
5. Loaded into SQLite (`data/processed/inventory_analytics.db`) & Oracle (`sql/01_schema_ddl.sql`) for SQL analytics and PL/SQL alerting (`sql/04_plsql_stock_alert.sql`).

## 3. Core Mart Columns (`mart_inventory_rop.csv`)
- `product_id`, `warehouse_id`: Composite grain (477 clean SKU-Warehouse pairs).
- `on_hand_qty`: Current physical units on hand (negative raw values clamped to 0 and flagged).
- `avg_daily_demand`: Annual units sold divided by 365.
- `effective_lead_time_days`: Observed PO mean lead time (when >= 2 POs exist), else supplier baseline.
- `safety_stock`: 95% service-level buffer (`Z=1.65`) accounting for both demand and lead-time variance.
- `reorder_point`: `ceil(avg_daily_demand * effective_lead_time_days + safety_stock)`.
- `stock_cover_days`: `on_hand_qty / avg_daily_demand` (`999.0` for zero-sales items).
- `stock_status`: `OUT_OF_STOCK`, `CRITICAL_REORDER`, `REORDER_NOW`, `HEALTHY`, or `DEAD_STOCK`.
