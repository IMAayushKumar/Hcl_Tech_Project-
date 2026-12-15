"""
Deterministic synthetic dataset generator for Inventory and Stock-Out Analysis.

Generates realistic multi-table retail & supply chain data (suppliers, warehouses,
products, inventory_snapshots, daily_sales, purchase_orders) with documented
data-quality anomalies so the cleaning & validation pipeline is genuinely exercised.

NOTE: All records are synthetic (seed=42) and clearly labeled as such.
"""

from __future__ import annotations

import logging
from pathlib import Path
import numpy as np
import pandas as pd

LOGGER = logging.getLogger(__name__)


def generate_all_raw_datasets(raw_dir: Path, seed: int = 42) -> dict[str, Path]:
    """Generate all raw CSV datasets in ``raw_dir`` and return file paths."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    # 1. Warehouses
    warehouses = pd.DataFrame(
        [
            ("WH-N01", "North Central Hub", "North", "Delhi NCR", 120000),
            ("WH-S01", "South Logistics Park", "South", "Bengaluru", 110000),
            ("WH-E01", "East Distribution Center", "East", "Kolkata", 85000),
            ("WH-W01", "West Fulfillment Center", "West", "Mumbai", 130000),
        ],
        columns=["warehouse_id", "warehouse_name", "region", "city", "capacity_units"],
    )

    # 2. Suppliers (15 suppliers)
    supplier_rows = []
    regions = ["North", "South", "East", "West"]
    cities = {"North": "Gurugram", "South": "Chennai", "East": "Bhubaneswar", "West": "Pune"}
    for i in range(1, 16):
        reg = regions[(i - 1) % 4]
        avg_lt = int(rng.integers(3, 18))
        lt_std = round(float(rng.uniform(0.8, 4.5)), 2)
        rel = round(float(rng.uniform(0.78, 0.98)), 3)
        supplier_rows.append(
            {
                "supplier_id": f"SUP-{i:03d}",
                "supplier_name": f"Apex Supply Co {i:02d}",
                "region": reg,
                "city": cities[reg],
                "avg_lead_time_days": avg_lt,
                "lead_time_std_days": lt_std,
                "reliability_score": rel,
            }
        )
    suppliers = pd.DataFrame(supplier_rows)

    # 3. Products (120 SKUs across 5 categories)
    categories = {
        "Electronics": ["Wireless Earbuds", "USB-C Hub", "Smart Watch", "Power Bank", "Bluetooth Speaker"],
        "Apparel": ["Cotton T-Shirt", "Denim Jeans", "Running Shoes", "Winter Jacket", "Polo Shirt"],
        "Home & Kitchen": ["Air Fryer", "Coffee Maker", "Nonstick Pan", "Water Purifier Filter", "LED Desk Lamp"],
        "FMCG & Groceries": ["Organic Oats", "Cold Brew Pack", "Olive Oil 1L", "Green Tea Box", "Protein Bar Box"],
        "Health & Personal Care": ["Vitamin D3", "Sunscreen SPF50", "Electric Toothbrush", "Face Serum", "Hand Sanitizer"],
    }
    product_rows = []
    sku_idx = 1
    for cat, sub_items in categories.items():
        for j in range(24):  # 24 * 5 = 120 SKUs
            base_name = sub_items[j % len(sub_items)]
            variant = f"V{(j // len(sub_items)) + 1}"
            unit_cost = round(float(rng.uniform(4.5, 180.0)), 2)
            margin = float(rng.uniform(1.25, 1.85))
            unit_price = round(unit_cost * margin, 2)
            sup_id = f"SUP-{int(rng.integers(1, 16)):03d}"
            product_rows.append(
                {
                    "product_id": f"PRD-{sku_idx:04d}",
                    "sku_code": f"SKU-{cat[:3].upper()}-{sku_idx:04d}",
                    "product_name": f"{base_name} {variant}",
                    "category": cat,
                    "sub_category": base_name,
                    "supplier_id": sup_id,
                    "unit_cost": unit_cost,
                    "unit_price": unit_price,
                    "reorder_cost": round(float(rng.uniform(15.0, 65.0)), 2),
                    "holding_cost_rate": round(float(rng.uniform(0.15, 0.28)), 2),
                }
            )
            sku_idx += 1
    products = pd.DataFrame(product_rows)

    # 4. Daily Sales (2025-01-01 to 2025-12-31)
    # Deliberately leave last 6 SKUs (PRD-0115 .. PRD-0120) with ZERO sales!
    dates = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    active_products = products.iloc[:114].copy()
    wh_ids = warehouses["warehouse_id"].tolist()
    segments = ["Consumer", "Corporate", "Wholesale"]
    channels = ["Online", "Retail Store", "B2B Portal"]

    # Assign each active product a base daily demand lambda
    demand_lambdas = rng.uniform(0.8, 18.0, size=len(active_products))

    sales_rows = []
    sale_counter = 1
    for day_idx, dt in enumerate(dates):
        # Seasonal multiplier (Q4 peak)
        month = dt.month
        season_mult = 1.35 if month in (10, 11, 12) else (0.90 if month in (2, 3) else 1.0)
        # Sample ~55 product-warehouse transactions per day -> ~20,075 rows
        sampled_indices = rng.choice(len(active_products), size=55, replace=True)
        for p_idx in sampled_indices:
            prod = active_products.iloc[p_idx]
            lam = demand_lambdas[p_idx] * season_mult
            qty = int(rng.poisson(lam=max(lam * 0.4, 0.5)))
            if qty <= 0:
                qty = 1
            wh = wh_ids[int(rng.integers(0, len(wh_ids)))]
            disc = float(rng.choice([0.0, 0.0, 0.0, 0.05, 0.10, 0.15]))
            sales_rows.append(
                {
                    "sale_id": f"SAL-{sale_counter:06d}",
                    "sale_date": dt.strftime("%Y-%m-%d"),
                    "product_id": prod["product_id"],
                    "warehouse_id": wh,
                    "units_sold": qty,
                    "unit_price": prod["unit_price"],
                    "discount_pct": disc,
                    "customer_segment": segments[int(rng.integers(0, len(segments)))],
                    "channel": channels[int(rng.integers(0, len(channels)))],
                }
            )
            sale_counter += 1

    daily_sales = pd.DataFrame(sales_rows)

    # Inject deliberate dirty records into daily_sales for cleaning tests:
    # - 12 duplicate rows
    dup_sales = daily_sales.iloc[:12].copy()
    # - 8 null units_sold rows
    daily_sales.loc[rng.choice(len(daily_sales), 8, replace=False), "units_sold"] = np.nan
    # - 5 negative units_sold rows (invalid)
    daily_sales.loc[rng.choice(len(daily_sales), 5, replace=False), "units_sold"] = -3
    # - 10 mixed date formats (DD/MM/YYYY)
    mixed_idx = rng.choice(len(daily_sales), 10, replace=False)
    daily_sales.loc[mixed_idx, "sale_date"] = pd.to_datetime(
        daily_sales.loc[mixed_idx, "sale_date"]
    ).dt.strftime("%d/%m/%Y")
    daily_sales = pd.concat([daily_sales, dup_sales], ignore_index=True)

    # 5. Inventory Snapshots (120 products * 4 warehouses = 480 rows)
    # Compute realistic demand per (product, warehouse) to create healthy, low-stock, and stock-out items
    clean_sales_est = (
        daily_sales.dropna(subset=["units_sold"])
        .query("units_sold > 0")
        .groupby(["product_id", "warehouse_id"])["units_sold"]
        .sum()
        / 365.0
    ).to_dict()

    inv_rows = []
    for _, prod in products.iterrows():
        pid = prod["product_id"]
        sup_lt = float(
            suppliers.loc[suppliers["supplier_id"] == prod["supplier_id"], "avg_lead_time_days"].iloc[0]
        )
        for wh in wh_ids:
            avg_daily = clean_sales_est.get((pid, wh), 0.0)
            regime = float(rng.random())
            if pid >= "PRD-0115":
                # Zero-sales items still sitting in inventory
                on_hand = int(rng.integers(20, 150))
            elif regime < 0.14:
                # Stock-out (0 units)
                on_hand = 0
            elif regime < 0.34:
                # Below reorder point (critical / low stock)
                on_hand = int(max(1, round(avg_daily * sup_lt * rng.uniform(0.2, 0.85))))
            else:
                # Healthy stock (15 to 45 days of cover)
                on_hand = int(max(5, round(avg_daily * rng.uniform(15, 45))))

            inv_rows.append(
                {
                    "snapshot_date": "2025-12-31",
                    "product_id": pid,
                    "warehouse_id": wh,
                    "on_hand_qty": on_hand,
                    "reserved_qty": int(min(on_hand, rng.integers(0, 5))) if on_hand > 0 else 0,
                    "in_transit_qty": int(rng.choice([0, 0, 0, 25, 50, 100])),
                    "last_restock_date": (
                        pd.Timestamp("2025-12-31") - pd.Timedelta(days=int(rng.integers(1, 45)))
                    ).strftime("%Y-%m-%d"),
                }
            )

    inventory_snapshots = pd.DataFrame(inv_rows)
    # Inject deliberate dirty records into inventory_snapshots:
    # - 4 negative on_hand_qty records
    inventory_snapshots.loc[[5, 42, 118, 250], "on_hand_qty"] = [-12, -5, -1, -24]
    # - 3 missing warehouse_id records
    inventory_snapshots.loc[[15, 99, 310], "warehouse_id"] = np.nan
    # - 5 duplicate rows
    inventory_snapshots = pd.concat(
        [inventory_snapshots, inventory_snapshots.iloc[:5].copy()], ignore_index=True
    )

    # 6. Purchase Orders (~900 rows with lead-time variation)
    po_rows = []
    for i in range(1, 901):
        prod = products.iloc[int(rng.integers(0, len(products)))]
        sup = suppliers.loc[suppliers["supplier_id"] == prod["supplier_id"]].iloc[0]
        wh = wh_ids[int(rng.integers(0, len(wh_ids)))]
        order_dt = pd.Timestamp("2025-01-01") + pd.Timedelta(days=int(rng.integers(0, 350)))
        expected_lt = int(sup["avg_lead_time_days"])
        actual_lt = max(1, int(round(rng.normal(expected_lt, float(sup["lead_time_std_days"])))))
        expected_dt = order_dt + pd.Timedelta(days=expected_lt)
        received_dt = order_dt + pd.Timedelta(days=actual_lt)
        ordered_qty = int(rng.choice([50, 100, 150, 200, 300]))
        short_fill = rng.random() < (1.0 - float(sup["reliability_score"]))
        received_qty = int(ordered_qty * rng.uniform(0.75, 0.95)) if short_fill else ordered_qty
        po_rows.append(
            {
                "po_id": f"PO-{i:05d}",
                "product_id": prod["product_id"],
                "supplier_id": prod["supplier_id"],
                "warehouse_id": wh,
                "order_date": order_dt.strftime("%Y-%m-%d"),
                "expected_date": expected_dt.strftime("%Y-%m-%d"),
                "received_date": received_dt.strftime("%Y-%m-%d"),
                "ordered_qty": ordered_qty,
                "received_qty": received_qty,
                "po_status": "Received",
            }
        )
    purchase_orders = pd.DataFrame(po_rows)

    paths = {
        "warehouses": raw_dir / "warehouses.csv",
        "suppliers": raw_dir / "suppliers.csv",
        "products": raw_dir / "products.csv",
        "inventory_snapshots": raw_dir / "inventory_snapshots.csv",
        "daily_sales": raw_dir / "daily_sales.csv",
        "purchase_orders": raw_dir / "purchase_orders.csv",
    }
    warehouses.to_csv(paths["warehouses"], index=False)
    suppliers.to_csv(paths["suppliers"], index=False)
    products.to_csv(paths["products"], index=False)
    inventory_snapshots.to_csv(paths["inventory_snapshots"], index=False)
    daily_sales.to_csv(paths["daily_sales"], index=False)
    purchase_orders.to_csv(paths["purchase_orders"], index=False)

    LOGGER.info("Generated all raw datasets in %s", raw_dir)
    return paths


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    base_raw = Path(__file__).resolve().parents[2] / "data" / "raw"
    generate_all_raw_datasets(base_raw)
