"""Data cleaning and standardization module for inventory and sales tables."""

from __future__ import annotations

import logging
from dataclasses import dataclass
import pandas as pd

LOGGER = logging.getLogger(__name__)


@dataclass
class CleanedDatasetBundle:
    """Container for cleaned tables and cleaning audit metrics."""

    warehouses: pd.DataFrame
    suppliers: pd.DataFrame
    products: pd.DataFrame
    inventory_snapshots: pd.DataFrame
    daily_sales: pd.DataFrame
    purchase_orders: pd.DataFrame
    quarantine_records: pd.DataFrame
    cleaning_summary: dict[str, int]


def parse_mixed_dates(series: pd.Series) -> pd.Series:
    """Parse ISO (YYYY-MM-DD) dates first, then fallback to DD/MM/YYYY."""
    parsed = pd.to_datetime(series, format="%Y-%m-%d", errors="coerce")
    mask = parsed.isna() & series.notna()
    if mask.any():
        parsed.loc[mask] = pd.to_datetime(series.loc[mask], format="%d/%m/%Y", errors="coerce")
    return parsed


def clean_all_tables(tables: dict[str, pd.DataFrame]) -> CleanedDatasetBundle:
    """Clean and standardize all raw tables and return audit metrics."""
    warehouses = tables["warehouses"].drop_duplicates(subset=["warehouse_id"]).copy()
    suppliers = tables["suppliers"].drop_duplicates(subset=["supplier_id"]).copy()
    products = tables["products"].drop_duplicates(subset=["product_id"]).copy()

    quarantine_frames: list[pd.DataFrame] = []

    # 1. Clean daily_sales
    sales = tables["daily_sales"].copy()
    raw_sales_count = len(sales)
    sales["sale_date"] = parse_mixed_dates(sales["sale_date"])
    sales = sales.drop_duplicates(subset=["sale_id"], keep="first")
    after_dedup_sales = len(sales)

    invalid_sales_mask = (
        sales["sale_date"].isna()
        | sales["units_sold"].isna()
        | (sales["units_sold"] <= 0)
        | (sales["unit_price"] <= 0)
    )
    if invalid_sales_mask.any():
        q_sales = sales.loc[invalid_sales_mask, ["sale_id", "product_id", "warehouse_id", "units_sold"]].copy()
        q_sales["source_table"] = "daily_sales"
        q_sales["reason"] = "Invalid date, null units_sold, or non-positive units_sold"
        quarantine_frames.append(q_sales)

    sales = sales.loc[~invalid_sales_mask].copy()
    sales["units_sold"] = sales["units_sold"].astype(int)
    sales["discount_pct"] = sales["discount_pct"].fillna(0.0).clip(0.0, 1.0)
    sales["gross_revenue"] = (sales["units_sold"] * sales["unit_price"]).round(2)
    sales["net_revenue"] = (sales["gross_revenue"] * (1.0 - sales["discount_pct"])).round(2)
    sales["sale_year_month"] = sales["sale_date"].dt.to_period("M").astype(str)

    # 2. Clean inventory_snapshots
    inv = tables["inventory_snapshots"].copy()
    raw_inv_count = len(inv)
    inv["snapshot_date"] = parse_mixed_dates(inv["snapshot_date"])
    inv["last_restock_date"] = parse_mixed_dates(inv["last_restock_date"])

    null_wh_mask = inv["warehouse_id"].isna()
    if null_wh_mask.any():
        q_wh = inv.loc[null_wh_mask, ["product_id", "warehouse_id", "on_hand_qty"]].copy()
        q_wh["source_table"] = "inventory_snapshots"
        q_wh["reason"] = "Missing warehouse_id"
        quarantine_frames.append(q_wh)
    inv = inv.loc[~null_wh_mask].copy()

    inv = inv.drop_duplicates(subset=["product_id", "warehouse_id"], keep="first").copy()

    neg_stock_mask = inv["on_hand_qty"] < 0
    inv["negative_stock_corrected_flag"] = neg_stock_mask.astype(int)
    if neg_stock_mask.any():
        q_neg = inv.loc[neg_stock_mask, ["product_id", "warehouse_id", "on_hand_qty"]].copy()
        q_neg["source_table"] = "inventory_snapshots"
        q_neg["reason"] = "Negative on_hand_qty clamped to 0"
        quarantine_frames.append(q_neg)
        inv.loc[neg_stock_mask, "on_hand_qty"] = 0

    inv["on_hand_qty"] = inv["on_hand_qty"].astype(int)
    inv["reserved_qty"] = inv["reserved_qty"].fillna(0).astype(int).clip(lower=0)
    inv["in_transit_qty"] = inv["in_transit_qty"].fillna(0).astype(int).clip(lower=0)
    inv["available_qty"] = (inv["on_hand_qty"] - inv["reserved_qty"]).clip(lower=0)

    # 3. Clean purchase_orders
    pos = tables["purchase_orders"].copy()
    pos["order_date"] = parse_mixed_dates(pos["order_date"])
    pos["expected_date"] = parse_mixed_dates(pos["expected_date"])
    pos["received_date"] = parse_mixed_dates(pos["received_date"])
    pos = pos.drop_duplicates(subset=["po_id"], keep="first").copy()

    pos["expected_lead_time_days"] = (pos["expected_date"] - pos["order_date"]).dt.days.clip(lower=1)
    pos["actual_lead_time_days"] = (pos["received_date"] - pos["order_date"]).dt.days.clip(lower=1)
    pos["lead_time_variance_days"] = pos["actual_lead_time_days"] - pos["expected_lead_time_days"]
    pos["on_time_flag"] = (pos["received_date"] <= pos["expected_date"]).astype(int)
    pos["in_full_flag"] = (pos["received_qty"] >= pos["ordered_qty"]).astype(int)
    pos["otif_flag"] = ((pos["on_time_flag"] == 1) & (pos["in_full_flag"] == 1)).astype(int)

    quarantine_df = (
        pd.concat(quarantine_frames, ignore_index=True)
        if quarantine_frames
        else pd.DataFrame(columns=["source_table", "reason"])
    )

    summary = {
        "raw_sales_rows": int(raw_sales_count),
        "dedup_sales_rows": int(after_dedup_sales),
        "clean_sales_rows": int(len(sales)),
        "dropped_sales_rows": int(raw_sales_count - len(sales)),
        "raw_inventory_rows": int(raw_inv_count),
        "clean_inventory_rows": int(len(inv)),
        "negative_stock_corrected": int(neg_stock_mask.sum()),
        "clean_po_rows": int(len(pos)),
        "quarantined_rows": int(len(quarantine_df)),
    }

    LOGGER.info("Cleaning complete: %s", summary)

    return CleanedDatasetBundle(
        warehouses=warehouses,
        suppliers=suppliers,
        products=products,
        inventory_snapshots=inv,
        daily_sales=sales,
        purchase_orders=pos,
        quarantine_records=quarantine_df,
        cleaning_summary=summary,
    )
