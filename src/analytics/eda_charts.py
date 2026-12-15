"""Exploratory Data Analysis (EDA) and Inventory KPI visualization generator."""

from __future__ import annotations

import logging
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

LOGGER = logging.getLogger(__name__)

sns.set_theme(style="whitegrid", palette="muted")


def generate_all_charts(
    rop_df: pd.DataFrame,
    sales_df: pd.DataFrame,
    po_df: pd.DataFrame,
    suppliers_df: pd.DataFrame,
    figures_dir: Path,
) -> list[Path]:
    """Generate all EDA & Inventory KPI figures and return saved file paths."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    # 1. Stock Status Distribution
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    status_order = ["OUT_OF_STOCK", "CRITICAL_REORDER", "REORDER_NOW", "HEALTHY", "DEAD_STOCK"]
    status_counts = rop_df["stock_status"].value_counts().reindex(status_order, fill_value=0)
    palette = ["#d62728", "#ff7f0e", "#f7b6d2", "#2ca02c", "#7f7f7f"]
    sns.barplot(x=status_counts.index, y=status_counts.values, hue=status_counts.index, palette=palette, legend=False, ax=axes[0])
    axes[0].set_title("SKU-Warehouse Count by Stock Status")
    axes[0].set_ylabel("SKU-Warehouse Pairs")
    axes[0].tick_params(axis="x", rotation=25)
    for i, v in enumerate(status_counts.values):
        axes[0].text(i, v + 2, str(int(v)), ha="center", fontsize=9)

    status_val = rop_df.groupby("stock_status")["inventory_value"].sum().reindex(status_order, fill_value=0) / 1000.0
    sns.barplot(x=status_val.index, y=status_val.values, hue=status_val.index, palette=palette, legend=False, ax=axes[1])
    axes[1].set_title("Inventory Value ($K) by Stock Status")
    axes[1].set_ylabel("Inventory Value ($ Thousands)")
    axes[1].tick_params(axis="x", rotation=25)
    plt.tight_layout()
    p1 = figures_dir / "01_stock_status_distribution.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    saved.append(p1)

    # 2. Category Revenue vs Stock-Out / Below-ROP Rate
    cat_summary = (
        rop_df.groupby("category", as_index=False)
        .agg(
            annual_revenue=("annual_net_revenue", "sum"),
            below_rop_pct=("is_below_rop", lambda s: 100.0 * s.mean()),
            stockout_count=("is_stock_out", "sum"),
        )
        .sort_values("annual_revenue", ascending=False)
    )
    fig, ax1 = plt.subplots(figsize=(10, 5))
    sns.barplot(data=cat_summary, x="category", y="annual_revenue", color="#1f77b4", alpha=0.85, ax=ax1)
    ax1.set_ylabel("Annual Net Revenue ($)", color="#1f77b4")
    ax1.tick_params(axis="x", rotation=15)
    ax2 = ax1.twinx()
    sns.lineplot(data=cat_summary, x="category", y="below_rop_pct", color="#d62728", marker="o", linewidth=2.5, ax=ax2)
    ax2.set_ylabel("Below-ROP Rate (%)", color="#d62728")
    ax1.set_title("Category Annual Net Revenue vs. Below-ROP Risk Rate (%)")
    plt.tight_layout()
    p2 = figures_dir / "02_category_stockout_and_revenue.png"
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    saved.append(p2)

    # 3. Monthly Sales Trend
    monthly = (
        sales_df.groupby("sale_year_month", as_index=False)
        .agg(net_revenue=("net_revenue", "sum"), units_sold=("units_sold", "sum"))
        .sort_values("sale_year_month")
    )
    fig, ax1 = plt.subplots(figsize=(11, 5))
    sns.lineplot(data=monthly, x="sale_year_month", y="net_revenue", marker="o", linewidth=2.2, color="#1f77b4", ax=ax1)
    ax1.set_title("Monthly Net Revenue Trend (2025)")
    ax1.set_xlabel("Month")
    ax1.set_ylabel("Net Revenue ($)")
    ax1.tick_params(axis="x", rotation=35)
    plt.tight_layout()
    p3 = figures_dir / "03_monthly_sales_trend.png"
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    saved.append(p3)

    # 4. Regional Warehouse KPIs
    wh_summary = (
        rop_df.groupby(["warehouse_id", "region"], as_index=False)
        .agg(
            inventory_value=("inventory_value", "sum"),
            out_of_stock=("is_stock_out", "sum"),
            below_rop=("is_below_rop", "sum"),
        )
    )
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    sns.barplot(data=wh_summary, x="region", y="inventory_value", color="#2ca02c", ax=axes[0])
    axes[0].set_title("On-Hand Inventory Value by Region")
    axes[0].set_ylabel("Inventory Value ($)")
    wh_melted = wh_summary.melt(id_vars=["region"], value_vars=["out_of_stock", "below_rop"], var_name="metric", value_name="count")
    sns.barplot(data=wh_melted, x="region", y="count", hue="metric", ax=axes[1])
    axes[1].set_title("Stock-Out & Below-ROP SKU Counts by Region")
    axes[1].set_ylabel("SKU Count")
    plt.tight_layout()
    p4 = figures_dir / "04_regional_warehouse_kpis.png"
    fig.savefig(p4, dpi=150)
    plt.close(fig)
    saved.append(p4)

    # 5. Supplier Lead-Time Variance & OTIF
    sup_perf = (
        po_df.groupby("supplier_id", as_index=False)
        .agg(
            avg_actual_lt=("actual_lead_time_days", "mean"),
            avg_expected_lt=("expected_lead_time_days", "mean"),
            otif_rate=("otif_flag", lambda s: 100.0 * s.mean()),
        )
        .merge(suppliers_df[["supplier_id", "supplier_name"]], on="supplier_id", how="left")
        .sort_values("otif_rate", ascending=True)
    )
    fig, ax = plt.subplots(figsize=(10, 5.5))
    sns.barplot(data=sup_perf, y="supplier_id", x="otif_rate", color="#ff7f0e", ax=ax)
    ax.set_title("Supplier On-Time In-Full (OTIF %) Performance")
    ax.set_xlabel("OTIF Rate (%)")
    ax.set_ylabel("Supplier ID")
    ax.set_xlim(0, 105)
    plt.tight_layout()
    p5 = figures_dir / "05_supplier_lead_time_otif.png"
    fig.savefig(p5, dpi=150)
    plt.close(fig)
    saved.append(p5)

    LOGGER.info("Generated %d EDA figures in %s", len(saved), figures_dir)
    return saved
