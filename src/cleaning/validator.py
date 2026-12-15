"""Data profiling and data quality audit module."""

from __future__ import annotations

import logging
from typing import Any
import pandas as pd

LOGGER = logging.getLogger(__name__)


def profile_raw_tables(tables: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Profile all raw tables for missing values, duplicates, negatives, and date issues."""
    sales = tables["daily_sales"]
    inv = tables["inventory_snapshots"]
    pos = tables["purchase_orders"]
    products = tables["products"]

    sales_dates_iso = pd.to_datetime(sales["sale_date"], format="%Y-%m-%d", errors="coerce")
    mixed_date_count = int(sales_dates_iso.isna().sum())

    profile: dict[str, Any] = {
        "row_counts": {name: int(len(df)) for name, df in tables.items()},
        "daily_sales": {
            "total_rows": int(len(sales)),
            "duplicate_sale_ids": int(sales.duplicated(subset=["sale_id"]).sum()),
            "null_units_sold": int(sales["units_sold"].isna().sum()),
            "negative_units_sold": int((sales["units_sold"].fillna(0) < 0).sum()),
            "non_iso_date_formats": mixed_date_count,
        },
        "inventory_snapshots": {
            "total_rows": int(len(inv)),
            "null_warehouse_id": int(inv["warehouse_id"].isna().sum()),
            "duplicate_sku_warehouse": int(
                inv.dropna(subset=["warehouse_id"]).duplicated(subset=["product_id", "warehouse_id"]).sum()
            ),
            "negative_on_hand_qty": int((inv["on_hand_qty"].fillna(0) < 0).sum()),
        },
        "purchase_orders": {
            "total_rows": int(len(pos)),
            "duplicate_po_ids": int(pos.duplicated(subset=["po_id"]).sum()),
            "null_received_date": int(pos["received_date"].isna().sum()),
        },
        "zero_sales_products": int(
            len(set(products["product_id"]) - set(sales.dropna(subset=["units_sold"]).query("units_sold > 0")["product_id"]))
        ),
    }

    LOGGER.info(
        "Raw profile: sales=%d (dups=%d, null_qty=%d, neg_qty=%d, mixed_dates=%d), "
        "inv=%d (null_wh=%d, dups=%d, neg_stock=%d), zero_sales_skus=%d",
        profile["daily_sales"]["total_rows"],
        profile["daily_sales"]["duplicate_sale_ids"],
        profile["daily_sales"]["null_units_sold"],
        profile["daily_sales"]["negative_units_sold"],
        profile["daily_sales"]["non_iso_date_formats"],
        profile["inventory_snapshots"]["total_rows"],
        profile["inventory_snapshots"]["null_warehouse_id"],
        profile["inventory_snapshots"]["duplicate_sku_warehouse"],
        profile["inventory_snapshots"]["negative_on_hand_qty"],
        profile["zero_sales_products"],
    )
    return profile
