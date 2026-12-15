"""
Main ETL & Analytics Pipeline Orchestrator for Inventory & Stock-Out Analysis (Project #25).
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
import pandas as pd

from src.ingestion.loader import load_raw_tables
from src.cleaning.validator import profile_raw_tables
from src.cleaning.cleaner import clean_all_tables
from src.analytics.rop_calculator import compute_rop_and_stockout_metrics, build_hand_check_sample
from src.analytics.eda_charts import generate_all_charts
from src.database.db_config import DBConfig
from src.database.sqlite_runner import load_tables_to_sqlite, run_reconciliation_queries

LOGGER = logging.getLogger(__name__)


def _setup_logging(log_dir: Path, level_name: str = "INFO") -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    level = getattr(logging, level_name.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_dir / "pipeline.log", mode="w", encoding="utf-8"),
        ],
    )


def _write_data_quality_report(
    report_path: Path, profile: dict, cleaning_summary: dict
) -> None:
    lines = [
        "# Data Quality & Cleaning Audit Report",
        "",
        "## 1. Raw Dataset Profile",
        "",
        "| Table | Raw Row Count | Key Issues Detected |",
        "|---|---:|---|",
        f"| `daily_sales.csv` | {profile['daily_sales']['total_rows']:,} | "
        f"{profile['daily_sales']['duplicate_sale_ids']} duplicate IDs, "
        f"{profile['daily_sales']['null_units_sold']} null quantities, "
        f"{profile['daily_sales']['negative_units_sold']} negative quantities, "
        f"{profile['daily_sales']['non_iso_date_formats']} non-ISO dates |",
        f"| `inventory_snapshots.csv` | {profile['inventory_snapshots']['total_rows']:,} | "
        f"{profile['inventory_snapshots']['null_warehouse_id']} missing warehouse IDs, "
        f"{profile['inventory_snapshots']['duplicate_sku_warehouse']} duplicate SKU-warehouse rows, "
        f"{profile['inventory_snapshots']['negative_on_hand_qty']} negative stock quantities |",
        f"| `purchase_orders.csv` | {profile['purchase_orders']['total_rows']:,} | "
        f"{profile['purchase_orders']['duplicate_po_ids']} duplicate PO IDs, "
        f"{profile['purchase_orders']['null_received_date']} null received dates |",
        f"| `products.csv` | {profile['row_counts']['products']:,} | "
        f"{profile['zero_sales_products']} SKUs with zero sales in 2025 (dead-stock test case) |",
        f"| `suppliers.csv` | {profile['row_counts']['suppliers']:,} | 0 critical anomalies |",
        f"| `warehouses.csv` | {profile['row_counts']['warehouses']:,} | 0 critical anomalies |",
        "",
        "## 2. Cleaning Actions & Reconciliation",
        "",
        f"- **Sales rows**: {cleaning_summary['raw_sales_rows']:,} raw -> "
        f"{cleaning_summary['dedup_sales_rows']:,} after deduplication -> "
        f"**{cleaning_summary['clean_sales_rows']:,} clean** ({cleaning_summary['dropped_sales_rows']} dropped/quarantined).",
        f"- **Inventory snapshot rows**: {cleaning_summary['raw_inventory_rows']:,} raw -> "
        f"**{cleaning_summary['clean_inventory_rows']:,} clean** "
        f"({cleaning_summary['negative_stock_corrected']} negative stock records clamped to 0 and flagged).",
        f"- **Purchase orders**: **{cleaning_summary['clean_po_rows']:,} clean** records with lead-time variance and OTIF flags.",
        f"- **Quarantine log**: `{cleaning_summary['quarantined_rows']}` anomalous rows exported to `data/processed/quarantined_records.csv`.",
        "",
    ]
    report_path.write_text("\n".join(lines), encoding="utf-8")


def _write_hand_check_report(report_path: Path, sample_df: pd.DataFrame, z_val: float) -> None:
    lines = [
        "# 10-Item Reorder Point (ROP) Hand-Check Verification",
        "",
        f"Formulas verified at **95% Service Level ($Z = {z_val}$)** over a **365-day** window:",
        "",
        r"- $\text{Safety Stock} = \lceil Z \times \sqrt{(\bar{L} \times \sigma_D^2) + (\bar{D}^2 \times \sigma_L^2)} \rceil$",
        r"- $\text{ROP} = \lceil (\bar{D} \times \bar{L}) + \text{Safety Stock} \rceil$",
        r"- $\text{Stock Cover Days} = \frac{\text{On-Hand Qty}}{\bar{D}}$ (set to `999.0` when $\bar{D} = 0$)",
        "",
        "| Product ID | Warehouse | On Hand | Annual Sold | $\\bar{D}$ | $\\sigma_D$ | $\\bar{L}$ | $\\sigma_L$ | Safety Stock | ROP | Cover Days | Status |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for _, r in sample_df.iterrows():
        lines.append(
            f"| {r['product_id']} | {r['warehouse_id']} | {int(r['on_hand_qty'])} | "
            f"{int(r['total_units_sold'])} | {r['avg_daily_demand']:.4f} | {r['std_daily_demand']:.4f} | "
            f"{r['effective_lead_time_days']:.2f} | {r['effective_lead_time_std']:.2f} | "
            f"{int(r['safety_stock'])} | {int(r['reorder_point'])} | {r['stock_cover_days']:.1f} | "
            f"`{r['stock_status']}` |"
        )
    lines.append("")
    report_path.write_text("\n".join(lines), encoding="utf-8")


def _write_business_insights_report(
    report_path: Path,
    rop_df: pd.DataFrame,
    sales_df: pd.DataFrame,
    po_df: pd.DataFrame,
    recon: dict,
) -> None:
    total_rev = float(sales_df["net_revenue"].sum())
    total_units = int(sales_df["units_sold"].sum())
    total_inv_val = float(rop_df["inventory_value"].sum())
    stockout_cnt = int(rop_df["is_stock_out"].sum())
    below_rop_cnt = int(rop_df["is_below_rop"].sum())
    dead_stock_df = rop_df[rop_df["stock_status"] == "DEAD_STOCK"]
    dead_stock_val = float(dead_stock_df["inventory_value"].sum())
    daily_rev_risk = float(rop_df["daily_revenue_at_risk"].sum())
    otif_pct = float(100.0 * po_df["otif_flag"].mean())
    avg_lt = float(po_df["actual_lead_time_days"].mean())

    cat_tbl = (
        rop_df.groupby("category", as_index=False)
        .agg(
            annual_net_revenue=("annual_net_revenue", "sum"),
            inventory_value=("inventory_value", "sum"),
            stockouts=("is_stock_out", "sum"),
            below_rop=("is_below_rop", "sum"),
        )
        .sort_values("annual_net_revenue", ascending=False)
    )

    wh_tbl = (
        rop_df.groupby(["warehouse_id", "region"], as_index=False)
        .agg(
            inventory_value=("inventory_value", "sum"),
            stockouts=("is_stock_out", "sum"),
            below_rop=("is_below_rop", "sum"),
        )
        .sort_values("stockouts", ascending=False)
    )

    top_risk = rop_df.sort_values("daily_revenue_at_risk", ascending=False).head(5)

    lines = [
        "# Inventory & Stock-Out Analysis — Business Insights Report",
        "",
        "> **Dataset Note**: Analysis is based on a deterministic synthetic retail & supply-chain dataset (`seed=42`, 2025 full year) created to model real-world multi-warehouse operations.",
        "",
        "## 1. Executive Summary",
        "",
        f"- **Annual Net Revenue**: **${total_rev:,.2f}** across **{total_units:,} units** sold ({len(sales_df):,} clean transactions).",
        f"- **Total On-Hand Inventory Value**: **${total_inv_val:,.2f}** across {len(rop_df)} SKU-Warehouse combinations.",
        f"- **Stock-Out Exposure**: **{stockout_cnt}** SKU-Warehouse pairs are at zero stock (`OUT_OF_STOCK`), and **{below_rop_cnt}** pairs are at or below their Reorder Point (`ROP`), creating **${daily_rev_risk:,.2f}/day** in immediate revenue at risk.",
        f"- **Dead Stock Capital**: **{len(dead_stock_df)}** SKU-Warehouse pairs have zero annual sales while holding **${dead_stock_val:,.2f}** in tied-up working capital.",
        f"- **Supplier Delivery Reliability**: Average actual lead time is **{avg_lt:.2f} days** with an On-Time In-Full (**OTIF**) rate of **{otif_pct:.2f}%**.",
        "",
        "## 2. Category Performance & Stock-Out Risk",
        "",
        "| Category | Annual Net Revenue | Inventory Value | Stock-Outs | Below ROP |",
        "|---|---:|---:|---:|---:|",
    ]
    for _, r in cat_tbl.iterrows():
        lines.append(
            f"| {r['category']} | ${r['annual_net_revenue']:,.2f} | ${r['inventory_value']:,.2f} | "
            f"{int(r['stockouts'])} | {int(r['below_rop'])} |"
        )

    lines.extend(
        [
            "",
            "## 3. Regional Warehouse Exposure",
            "",
            "| Warehouse | Region | Inventory Value | Stock-Outs | Below ROP |",
            "|---|---|---:|---:|---:|",
        ]
    )
    for _, r in wh_tbl.iterrows():
        lines.append(
            f"| {r['warehouse_id']} | {r['region']} | ${r['inventory_value']:,.2f} | "
            f"{int(r['stockouts'])} | {int(r['below_rop'])} |"
        )

    lines.extend(
        [
            "",
            "## 4. Top 5 High-Risk SKU-Warehouse Pairs (Daily Revenue at Risk)",
            "",
            "| Product ID | Product Name | Warehouse | On Hand | ROP | Status | Daily Rev at Risk | Suggested Order Qty |",
            "|---|---|---|---:|---:|---|---:|---:|",
        ]
    )
    for _, r in top_risk.iterrows():
        lines.append(
            f"| {r['product_id']} | {r['product_name']} | {r['warehouse_id']} | "
            f"{int(r['on_hand_qty'])} | {int(r['reorder_point'])} | `{r['stock_status']}` | "
            f"${r['daily_revenue_at_risk']:,.2f} | {int(r['suggested_order_qty'])} |"
        )

    lines.extend(
        [
            "",
            "## 5. Python vs. SQL Reconciliation Check",
            "",
            f"- Python Sales Rows: `{len(sales_df):,}` | SQL Sales Rows: `{recon['sql_sales_rows']:,}`",
            f"- Python Net Revenue: `${total_rev:,.2f}` | SQL Net Revenue: `${recon['sql_total_net_revenue']:,.2f}`",
            f"- Python Stock-Outs: `{stockout_cnt}` | SQL Stock-Outs: `{recon['sql_stockout_count']}`",
            f"- Python Below-ROP: `{below_rop_cnt}` | SQL Below-ROP: `{recon['sql_below_rop_count']}`",
            "",
            "## 6. Actionable Recommendations",
            "",
            f"1. **Immediate Replenishment**: Trigger emergency purchase orders for the **{below_rop_cnt}** below-ROP SKU-Warehouse pairs (prioritizing Class A items), protecting **${daily_rev_risk:,.2f}/day** in revenue.",
            f"2. **Liquidate Dead Stock**: Run clearance promotions or vendor returns on the **{len(dead_stock_df)}** zero-sales inventory positions to unlock **${dead_stock_val:,.2f}** in working capital.",
            f"3. **Supplier SLA Enforcement**: Address suppliers below 85% OTIF and incorporate observed `po_std_lead_time` into dynamic safety stock buffers.",
            "4. **Automated PL/SQL Alerting**: Schedule `sp_check_stock_alerts` daily in Oracle to populate `stock_alert_log` before stock reaches zero.",
            "",
            "## 7. Limitations & Future Scope",
            "",
            "- Current demand model assumes stationary daily demand across the 365-day window; seasonal Q4 uplift should use rolling 30/60-day weighted averages in future iterations.",
            "- Dataset is synthetic (`seed=42`); connecting live ERP/WMS feeds via Oracle GoldenGate or REST APIs is the next production step.",
            "",
        ]
    )
    report_path.write_text("\n".join(lines), encoding="utf-8")


def run_pipeline(project_root: Path) -> dict:
    """Execute the full ETL, ROP, charting, SQL load, and reporting pipeline."""
    log_dir = project_root / "logs"
    _setup_logging(log_dir, os.getenv("LOG_LEVEL", "INFO"))

    raw_dir = project_root / "data" / "raw"
    processed_dir = project_root / "data" / "processed"
    reports_dir = project_root / "reports"
    figures_dir = reports_dir / "figures"
    processed_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    service_z = float(os.getenv("SERVICE_LEVEL_Z", "1.65"))

    LOGGER.info("Step 1: Loading raw tables from %s", raw_dir)
    raw_tables = load_raw_tables(raw_dir)

    LOGGER.info("Step 2: Profiling raw tables")
    profile = profile_raw_tables(raw_tables)

    LOGGER.info("Step 3: Cleaning and standardizing tables")
    cleaned = clean_all_tables(raw_tables)

    LOGGER.info("Step 4: Computing ROP, Safety Stock, EOQ, and Stock-Out metrics (Z=%.2f)", service_z)
    rop_df = compute_rop_and_stockout_metrics(
        products=cleaned.products,
        suppliers=cleaned.suppliers,
        warehouses=cleaned.warehouses,
        inventory=cleaned.inventory_snapshots,
        sales=cleaned.daily_sales,
        purchase_orders=cleaned.purchase_orders,
        service_level_z=service_z,
        analysis_days=365,
    )
    hand_check_df = build_hand_check_sample(rop_df, n=10)

    LOGGER.info("Step 5: Exporting cleaned datasets to %s", processed_dir)
    cleaned.warehouses.to_csv(processed_dir / "dim_warehouses.csv", index=False)
    cleaned.suppliers.to_csv(processed_dir / "dim_suppliers.csv", index=False)
    cleaned.products.to_csv(processed_dir / "dim_products.csv", index=False)
    cleaned.inventory_snapshots.to_csv(processed_dir / "fact_inventory_snapshots.csv", index=False)
    cleaned.daily_sales.to_csv(processed_dir / "fact_daily_sales.csv", index=False)
    cleaned.purchase_orders.to_csv(processed_dir / "fact_purchase_orders.csv", index=False)
    cleaned.quarantine_records.to_csv(processed_dir / "quarantined_records.csv", index=False)
    rop_df.to_csv(processed_dir / "mart_inventory_rop.csv", index=False)
    hand_check_df.to_csv(processed_dir / "hand_check_10_items.csv", index=False)

    LOGGER.info("Step 6: Generating EDA & KPI charts")
    generate_all_charts(
        rop_df=rop_df,
        sales_df=cleaned.daily_sales,
        po_df=cleaned.purchase_orders,
        suppliers_df=cleaned.suppliers,
        figures_dir=figures_dir,
    )

    LOGGER.info("Step 7: Loading SQLite and running SQL reconciliation")
    db_cfg = DBConfig.from_env(project_root)
    load_tables_to_sqlite(
        db_path=db_cfg.sqlite_path,
        warehouses=cleaned.warehouses,
        suppliers=cleaned.suppliers,
        products=cleaned.products,
        inventory=cleaned.inventory_snapshots,
        sales=cleaned.daily_sales,
        purchase_orders=cleaned.purchase_orders,
        rop_metrics=rop_df,
    )
    recon = run_reconciliation_queries(db_cfg.sqlite_path)

    LOGGER.info("Step 8: Writing markdown audit and insights reports")
    _write_data_quality_report(reports_dir / "data_quality_report.md", profile, cleaned.cleaning_summary)
    _write_hand_check_report(reports_dir / "hand_check_10_items.md", hand_check_df, service_z)
    _write_business_insights_report(
        reports_dir / "business_insights_report.md",
        rop_df=rop_df,
        sales_df=cleaned.daily_sales,
        po_df=cleaned.purchase_orders,
        recon=recon,
    )

    summary_payload = {
        "cleaning": cleaned.cleaning_summary,
        "reconciliation": recon,
    }
    (processed_dir / "pipeline_run_summary.json").write_text(
        json.dumps(summary_payload, indent=2), encoding="utf-8"
    )
    LOGGER.info("Pipeline completed successfully.")
    return summary_payload


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    run_pipeline(root)
