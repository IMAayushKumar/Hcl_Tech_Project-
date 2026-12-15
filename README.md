# Inventory and Stock-Out Analysis (Project #25)

An industry-grade **Operations & Supply Chain Analytics** project built with **Python (Pandas, NumPy, Matplotlib, Seaborn)**, **Oracle SQL & PL/SQL**, **SQLite (local SQL verification)**, and **Power BI** (DAX, Power Query M, JSON Theme, and 4-page dashboard specification).

---

## Business Problem
Retail & e-commerce supply chains lose revenue to stock-outs on fast-moving SKUs while simultaneously locking working capital in dead stock. This project answers:
- Which SKU-Warehouse pairs are **out of stock** or **below their Reorder Point (ROP)**?
- How much **daily revenue is at risk** due to stock-outs and critical stock levels?
- How many **stock cover days** remain across regions and categories?
- Which suppliers have **high lead-time variance** or low **OTIF (On-Time In-Full)** reliability?
- Which zero-sales items represent **dead stock** tying up capital?

---

## Architecture
```text
Raw CSVs (data/raw/)
   │
   ▼  [src/ingestion/loader.py + src/cleaning/validator.py]
Data Validation & Profiling
   │
   ▼  [src/cleaning/cleaner.py]
Cleaned Star-Schema CSVs (data/processed/) + Quarantine Log
   │
   ├──▶ [src/analytics/rop_calculator.py] ──▶ ROP, Safety Stock, EOQ, Stock Cover Days
   ├──▶ [src/analytics/eda_charts.py]     ──▶ 5 EDA Figures (reports/figures/)
   ├──▶ [sql/01..05_*.sql]                ──▶ Oracle DDL, 10 Analytical Queries, PL/SQL Stock Alerting
   └──▶ [powerbi/*]                       ──▶ DAX Measures, Power Query M, Theme, Dashboard Spec
```

---

## Key Observed Results (Synthetic 2025 Dataset, `seed=42`)
- **Annual Net Revenue**: **\$11,502,420.48** across **87,290 units** sold (`20,062` clean transactions).
- **Total On-Hand Inventory Value**: **\$593,282.91** across **477** clean SKU-Warehouse pairs.
- **Stock-Out Exposure**: **58** pairs at zero stock (`OUT_OF_STOCK`) and **293** pairs at or below ROP (`is_below_rop = 1`), representing **\$12,478.54/day** in revenue at risk.
- **Dead Stock**: **24** zero-sales SKU-Warehouse pairs holding **\$128,331.25** in tied-up capital.
- **Supplier OTIF**: **54.22%** overall On-Time In-Full rate with **9.86 days** average actual lead time.
- **Python vs. SQL Reconciliation**: Exact match across sales rows (`20,062`), net revenue (`$11,502,420.48`), inventory value (`$593,282.91`), and stock-out count (`58`).

---

## Visual Outputs (EDA & Inventory KPIs)

| Stock Status & Capital Exposure | Category Revenue vs. Below-ROP Risk |
|---|---|
| ![Stock Status Distribution](reports/figures/01_stock_status_distribution.png) | ![Category Stock-Out & Revenue](reports/figures/02_category_stockout_and_revenue.png) |

| Monthly Net Revenue Trend | Regional Warehouse Exposure |
|---|---|
| ![Monthly Sales Trend](reports/figures/03_monthly_sales_trend.png) | ![Regional Warehouse KPIs](reports/figures/04_regional_warehouse_kpis.png) |

### Supplier OTIF Reliability
![Supplier OTIF](reports/figures/05_supplier_lead_time_otif.png)

---

## Repository Structure
```text
inventory-stockout-analysis/
├── data/
│   ├── raw/                  # Synthetic raw CSVs with documented anomalies
│   └── processed/            # Cleaned star-schema CSVs, SQLite DB, 10-item hand-check
├── docs/                     # Problem statement, KPIs, Mermaid ER diagram, data dictionary
├── notebooks/                # Jupyter notebook for interactive EDA & ROP verification
├── powerbi/                  # DAX measures, Power Query M, theme.json, dashboard spec
├── reports/                  # Data quality audit, 10-item hand-check, insights report, figures/
├── sql/                      # Oracle DDL, load guide, 10 queries, PL/SQL procedure, recon SQL
├── src/
│   ├── ingestion/            # Synthetic data generator & schema-validated CSV loader
│   ├── cleaning/             # Raw profiler & data cleaner with quarantine logging
│   ├── analytics/            # ROP/Safety Stock/EOQ engine & Matplotlib/Seaborn charts
│   ├── database/             # DB config & SQLite reconciliation runner
│   └── main.py               # End-to-end pipeline orchestrator
├── tests/                    # 12-case unittest suite (edge cases, ROP math, SQL recon)
├── .env.example
├── .gitignore
└── requirements.txt
```

---

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the End-to-End Pipeline
```bash
python -m src.main
```
This cleans the raw data, computes ROP & Safety Stock (`Z=1.65`), exports Power BI-ready CSVs to `data/processed/`, generates 5 charts in `reports/figures/`, loads `data/processed/inventory_analytics.db`, and writes all audit/insights reports.

### 3. Run the 12-Case Test Suite
```bash
python -m unittest tests/test_pipeline.py -v
```

### 4. Oracle Database & Power BI Setup
- **Oracle SQL / PL/SQL**: Run `sql/01_schema_ddl.sql`, load `data/processed/*.csv` per `sql/02_load_data.sql`, execute `sql/03_analytical_queries.sql`, and compile `sql/04_plsql_stock_alert.sql` (`EXEC sp_check_stock_alerts;`).
- **Power BI Desktop**: Follow `powerbi/dashboard_spec.md`, import `powerbi/power_query_m.pq`, paste `powerbi/dax_measures.dax`, and apply `powerbi/theme.json`.

---

## Limitations & Environment Notes
- **Synthetic Data**: All records are deterministically generated (`seed=42`) to model multi-warehouse retail operations.
- **Oracle & Power BI Desktop**: Oracle SQL/PLSQL scripts and Power BI DAX/M/specs are complete and ready, but were not executed inside a live Oracle instance or saved as a binary `.pbix` because neither Oracle DB nor Power BI Desktop is installed in this CLI environment. Local SQL logic was verified against `sqlite3`.
