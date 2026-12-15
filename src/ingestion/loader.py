"""Data ingestion module for loading and schema-validating raw CSV files."""

from __future__ import annotations

import logging
from pathlib import Path
import pandas as pd

LOGGER = logging.getLogger(__name__)

REQUIRED_SCHEMAS: dict[str, set[str]] = {
    "warehouses": {"warehouse_id", "warehouse_name", "region", "city", "capacity_units"},
    "suppliers": {
        "supplier_id",
        "supplier_name",
        "region",
        "city",
        "avg_lead_time_days",
        "lead_time_std_days",
        "reliability_score",
    },
    "products": {
        "product_id",
        "sku_code",
        "product_name",
        "category",
        "sub_category",
        "supplier_id",
        "unit_cost",
        "unit_price",
        "reorder_cost",
        "holding_cost_rate",
    },
    "inventory_snapshots": {
        "snapshot_date",
        "product_id",
        "warehouse_id",
        "on_hand_qty",
        "reserved_qty",
        "in_transit_qty",
        "last_restock_date",
    },
    "daily_sales": {
        "sale_id",
        "sale_date",
        "product_id",
        "warehouse_id",
        "units_sold",
        "unit_price",
        "discount_pct",
        "customer_segment",
        "channel",
    },
    "purchase_orders": {
        "po_id",
        "product_id",
        "supplier_id",
        "warehouse_id",
        "order_date",
        "expected_date",
        "received_date",
        "ordered_qty",
        "received_qty",
        "po_status",
    },
}


def load_raw_tables(raw_dir: Path) -> dict[str, pd.DataFrame]:
    """Load all raw CSV tables from ``raw_dir`` and validate required columns."""
    if not raw_dir.exists():
        raise FileNotFoundError(f"Raw data directory not found: {raw_dir}")

    tables: dict[str, pd.DataFrame] = {}
    for table_name, required_cols in REQUIRED_SCHEMAS.items():
        file_path = raw_dir / f"{table_name}.csv"
        if not file_path.exists():
            raise FileNotFoundError(f"Missing required raw dataset: {file_path}")

        df = pd.read_csv(file_path)
        missing_cols = required_cols - set(df.columns)
        if missing_cols:
            raise ValueError(f"Table '{table_name}' is missing columns: {sorted(missing_cols)}")

        tables[table_name] = df
        LOGGER.info("Loaded %-20s | rows=%6d | cols=%2d", table_name, len(df), len(df.columns))

    return tables
