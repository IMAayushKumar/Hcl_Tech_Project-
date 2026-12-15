"""SQLite local database loader and SQL reconciliation runner."""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
import pandas as pd

LOGGER = logging.getLogger(__name__)


def load_tables_to_sqlite(
    db_path: Path,
    warehouses: pd.DataFrame,
    suppliers: pd.DataFrame,
    products: pd.DataFrame,
    inventory: pd.DataFrame,
    sales: pd.DataFrame,
    purchase_orders: pd.DataFrame,
    rop_metrics: pd.DataFrame,
) -> None:
    """Persist cleaned tables and ROP analytics into SQLite for SQL verification."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        warehouses.to_sql("dim_warehouses", conn, if_exists="replace", index=False)
        suppliers.to_sql("dim_suppliers", conn, if_exists="replace", index=False)
        products.to_sql("dim_products", conn, if_exists="replace", index=False)
        inventory.to_sql("fact_inventory_snapshots", conn, if_exists="replace", index=False)
        sales.to_sql("fact_daily_sales", conn, if_exists="replace", index=False)
        purchase_orders.to_sql("fact_purchase_orders", conn, if_exists="replace", index=False)
        rop_metrics.to_sql("mart_inventory_rop", conn, if_exists="replace", index=False)
    LOGGER.info("Loaded 7 tables into SQLite database at %s", db_path)


def run_reconciliation_queries(db_path: Path) -> dict[str, float | int]:
    """Execute SQL aggregation checks in SQLite to reconcile against Python DataFrames."""
    with sqlite3.connect(db_path) as conn:
        cur = conn.cursor()
        sales_row = cur.execute(
            "SELECT COUNT(*), COALESCE(SUM(units_sold), 0), ROUND(COALESCE(SUM(net_revenue), 0), 2) FROM fact_daily_sales"
        ).fetchone()
        inv_row = cur.execute(
            "SELECT COUNT(*), COALESCE(SUM(on_hand_qty), 0), ROUND(COALESCE(SUM(inventory_value), 0), 2), "
            "COALESCE(SUM(is_stock_out), 0), COALESCE(SUM(is_below_rop), 0) FROM mart_inventory_rop"
        ).fetchone()
        po_row = cur.execute(
            "SELECT COUNT(*), ROUND(AVG(actual_lead_time_days), 4), ROUND(100.0 * AVG(otif_flag), 2) FROM fact_purchase_orders"
        ).fetchone()

    return {
        "sql_sales_rows": int(sales_row[0]),
        "sql_total_units_sold": int(sales_row[1]),
        "sql_total_net_revenue": float(sales_row[2]),
        "sql_inv_rows": int(inv_row[0]),
        "sql_total_on_hand_qty": int(inv_row[1]),
        "sql_total_inventory_value": float(inv_row[2]),
        "sql_stockout_count": int(inv_row[3]),
        "sql_below_rop_count": int(inv_row[4]),
        "sql_po_rows": int(po_row[0]),
        "sql_avg_actual_lt": float(po_row[1]),
        "sql_otif_pct": float(po_row[2]),
    }
