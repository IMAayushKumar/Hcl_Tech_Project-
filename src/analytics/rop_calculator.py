"""
Reorder Point (ROP), Safety Stock, Stock Cover Days, and Stock-Out Analytics Engine.

Implements standard supply chain inventory formulas:
- Average Daily Demand (D_bar) = total_units_sold / analysis_days
- Demand Std Dev (sigma_D) across all days in the analysis window (zeros included)
- Safety Stock = Z * sqrt((L_bar * sigma_D^2) + (D_bar^2 * sigma_L^2))
- Reorder Point (ROP) = (D_bar * L_bar) + Safety Stock
- Stock Cover Days = on_hand_qty / D_bar (capped/flagged when D_bar == 0)
"""

from __future__ import annotations

import logging
import math
import numpy as np
import pandas as pd

LOGGER = logging.getLogger(__name__)


def compute_rop_and_stockout_metrics(
    products: pd.DataFrame,
    suppliers: pd.DataFrame,
    warehouses: pd.DataFrame,
    inventory: pd.DataFrame,
    sales: pd.DataFrame,
    purchase_orders: pd.DataFrame,
    service_level_z: float = 1.65,
    analysis_days: int = 365,
) -> pd.DataFrame:
    """Compute SKU-Warehouse inventory KPIs, ROP, safety stock, and stock-out flags."""
    if analysis_days <= 0:
        raise ValueError("analysis_days must be positive.")

    # Aggregate daily demand per (product_id, warehouse_id, sale_date)
    daily_agg = (
        sales.groupby(["product_id", "warehouse_id", "sale_date"], as_index=False)
        .agg(daily_units=("units_sold", "sum"), daily_net_rev=("net_revenue", "sum"))
    )

    # Compute total units, total revenue, active days, and true daily variance over analysis_days
    sku_wh_sales = (
        daily_agg.groupby(["product_id", "warehouse_id"], as_index=False)
        .agg(
            total_units_sold=("daily_units", "sum"),
            annual_net_revenue=("daily_net_rev", "sum"),
            active_sales_days=("sale_date", "nunique"),
            sum_sq_units=("daily_units", lambda s: float(np.sum(np.square(s)))),
        )
    )

    # Exact population std dev across all analysis_days (including zero-sale days):
    # Var(X) = E[X^2] - (E[X])^2
    sku_wh_sales["avg_daily_demand"] = sku_wh_sales["total_units_sold"] / float(analysis_days)
    ex2 = sku_wh_sales["sum_sq_units"] / float(analysis_days)
    variance = (ex2 - np.square(sku_wh_sales["avg_daily_demand"])).clip(lower=0.0)
    sku_wh_sales["std_daily_demand"] = np.sqrt(variance)

    # Actual lead time statistics per (product_id, warehouse_id) from POs
    po_lt = (
        purchase_orders.groupby(["product_id", "warehouse_id"], as_index=False)
        .agg(
            po_count=("po_id", "count"),
            po_avg_lead_time=("actual_lead_time_days", "mean"),
            po_std_lead_time=("actual_lead_time_days", lambda s: float(s.std(ddof=0)) if len(s) > 1 else 0.0),
        )
    )

    # Merge inventory with products, suppliers, warehouses, sales stats, and PO lead times
    df = (
        inventory.merge(products, on="product_id", how="left")
        .merge(
            suppliers[["supplier_id", "supplier_name", "avg_lead_time_days", "lead_time_std_days", "reliability_score"]],
            on="supplier_id",
            how="left",
        )
        .merge(warehouses[["warehouse_id", "warehouse_name", "region", "city"]], on="warehouse_id", how="left")
        .merge(
            sku_wh_sales[
                [
                    "product_id",
                    "warehouse_id",
                    "total_units_sold",
                    "annual_net_revenue",
                    "active_sales_days",
                    "avg_daily_demand",
                    "std_daily_demand",
                ]
            ],
            on=["product_id", "warehouse_id"],
            how="left",
        )
        .merge(po_lt, on=["product_id", "warehouse_id"], how="left")
    )

    # Fill missing sales for zero-sales items
    for col in ["total_units_sold", "active_sales_days"]:
        df[col] = df[col].fillna(0).astype(int)
    for col in ["annual_net_revenue", "avg_daily_demand", "std_daily_demand"]:
        df[col] = df[col].fillna(0.0).astype(float)

    # Use PO observed lead time when >= 2 POs exist; otherwise supplier baseline
    use_po_lt = df["po_count"].fillna(0) >= 2
    df["effective_lead_time_days"] = np.where(
        use_po_lt, df["po_avg_lead_time"], df["avg_lead_time_days"]
    ).astype(float)
    df["effective_lead_time_std"] = np.where(
        use_po_lt, df["po_std_lead_time"], df["lead_time_std_days"]
    ).astype(float)

    # Safety Stock & Reorder Point
    combined_var = (
        df["effective_lead_time_days"] * np.square(df["std_daily_demand"])
        + np.square(df["avg_daily_demand"]) * np.square(df["effective_lead_time_std"])
    )
    df["safety_stock"] = np.ceil(service_level_z * np.sqrt(combined_var)).astype(int)
    df["lead_time_demand"] = df["avg_daily_demand"] * df["effective_lead_time_days"]
    df["reorder_point"] = np.ceil(df["lead_time_demand"] + df["safety_stock"]).astype(int)

    # Zero-sales items should have ROP = 0
    zero_demand_mask = df["avg_daily_demand"] <= 0.0
    df.loc[zero_demand_mask, "safety_stock"] = 0
    df.loc[zero_demand_mask, "reorder_point"] = 0

    # EOQ = sqrt((2 * Annual_Demand * Reorder_Cost) / (Unit_Cost * Holding_Rate))
    annual_demand = df["total_units_sold"].astype(float)
    holding_cost_per_unit = (df["unit_cost"] * df["holding_cost_rate"]).clip(lower=0.01)
    df["eoq"] = np.where(
        annual_demand > 0,
        np.ceil(np.sqrt((2.0 * annual_demand * df["reorder_cost"]) / holding_cost_per_unit)),
        0,
    ).astype(int)

    # Stock Cover Days
    df["stock_cover_days"] = np.where(
        df["avg_daily_demand"] > 0,
        (df["on_hand_qty"] / df["avg_daily_demand"]).round(1),
        999.0,
    )

    # Flags & Status
    df["is_zero_sales"] = zero_demand_mask.astype(int)
    df["is_stock_out"] = (df["on_hand_qty"] == 0).astype(int)
    df["is_below_rop"] = ((df["avg_daily_demand"] > 0) & (df["on_hand_qty"] <= df["reorder_point"])).astype(int)

    def _classify_status(row: pd.Series) -> str:
        if row["is_zero_sales"] == 1:
            return "DEAD_STOCK" if row["on_hand_qty"] > 0 else "INACTIVE_ZERO"
        if row["on_hand_qty"] == 0:
            return "OUT_OF_STOCK"
        if row["on_hand_qty"] <= math.ceil(row["reorder_point"] * 0.5):
            return "CRITICAL_REORDER"
        if row["on_hand_qty"] <= row["reorder_point"]:
            return "REORDER_NOW"
        return "HEALTHY"

    df["stock_status"] = df.apply(_classify_status, axis=1)
    df["inventory_value"] = (df["on_hand_qty"] * df["unit_cost"]).round(2)
    df["suggested_order_qty"] = np.where(
        df["is_below_rop"] == 1,
        np.maximum(df["eoq"], df["reorder_point"] - df["on_hand_qty"] - df["in_transit_qty"]).clip(lower=0),
        0,
    ).astype(int)

    # Estimated daily revenue at risk for OUT_OF_STOCK or CRITICAL_REORDER items
    df["daily_revenue_at_risk"] = np.where(
        df["stock_status"].isin(["OUT_OF_STOCK", "CRITICAL_REORDER"]),
        (df["avg_daily_demand"] * df["unit_price"]).round(2),
        0.0,
    )

    # ABC Classification at SKU-Warehouse level by annual_net_revenue
    df = df.sort_values("annual_net_revenue", ascending=False).reset_index(drop=True)
    total_rev = df["annual_net_revenue"].sum()
    if total_rev > 0:
        cum_share = df["annual_net_revenue"].cumsum() / total_rev
        df["abc_class"] = np.where(cum_share <= 0.80, "A", np.where(cum_share <= 0.95, "B", "C"))
    else:
        df["abc_class"] = "C"

    # Round float columns for clean CSV/BI export
    for col in ["avg_daily_demand", "std_daily_demand", "effective_lead_time_days", "effective_lead_time_std", "lead_time_demand", "annual_net_revenue"]:
        df[col] = df[col].round(4 if "demand" in col else 2)

    LOGGER.info(
        "ROP computed for %d SKU-Warehouse pairs | Out-of-stock=%d | Below-ROP=%d | Dead-stock=%d",
        len(df),
        int(df["is_stock_out"].sum()),
        int(df["is_below_rop"].sum()),
        int((df["stock_status"] == "DEAD_STOCK").sum()),
    )
    return df


def build_hand_check_sample(rop_df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Select 10 representative items (out-of-stock, critical, healthy, zero-sales) for manual verification."""
    picks = []
    for status in ["OUT_OF_STOCK", "CRITICAL_REORDER", "REORDER_NOW", "HEALTHY", "DEAD_STOCK"]:
        subset = rop_df[rop_df["stock_status"] == status].head(2)
        picks.append(subset)
    sample = pd.concat(picks, ignore_index=True).head(n)
    cols = [
        "product_id",
        "product_name",
        "warehouse_id",
        "on_hand_qty",
        "total_units_sold",
        "avg_daily_demand",
        "std_daily_demand",
        "effective_lead_time_days",
        "effective_lead_time_std",
        "safety_stock",
        "reorder_point",
        "stock_cover_days",
        "stock_status",
    ]
    return sample[cols].copy()
