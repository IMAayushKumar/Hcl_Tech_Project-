# Data Quality & Cleaning Audit Report

## 1. Raw Dataset Profile

| Table | Raw Row Count | Key Issues Detected |
|---|---:|---|
| `daily_sales.csv` | 20,087 | 12 duplicate IDs, 8 null quantities, 5 negative quantities, 10 non-ISO dates |
| `inventory_snapshots.csv` | 485 | 3 missing warehouse IDs, 5 duplicate SKU-warehouse rows, 4 negative stock quantities |
| `purchase_orders.csv` | 900 | 0 duplicate PO IDs, 0 null received dates |
| `products.csv` | 120 | 6 SKUs with zero sales in 2025 (dead-stock test case) |
| `suppliers.csv` | 15 | 0 critical anomalies |
| `warehouses.csv` | 4 | 0 critical anomalies |

## 2. Cleaning Actions & Reconciliation

- **Sales rows**: 20,087 raw -> 20,075 after deduplication -> **20,062 clean** (25 dropped/quarantined).
- **Inventory snapshot rows**: 485 raw -> **477 clean** (4 negative stock records clamped to 0 and flagged).
- **Purchase orders**: **900 clean** records with lead-time variance and OTIF flags.
- **Quarantine log**: `20` anomalous rows exported to `data/processed/quarantined_records.csv`.
