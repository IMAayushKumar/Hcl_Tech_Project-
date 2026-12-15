"""
Comprehensive Test Suite (12 Test Cases) for Inventory & Stock-Out Analysis.
"""

from __future__ import annotations

import math
import unittest
from pathlib import Path
import pandas as pd

from src.ingestion.loader import load_raw_tables
from src.cleaning.cleaner import clean_all_tables, parse_mixed_dates
from src.analytics.rop_calculator import compute_rop_and_stockout_metrics
from src.database.sqlite_runner import run_reconciliation_queries

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


class TestInventoryPipeline(unittest.TestCase):
    """End-to-end validation and edge-case tests for Project #25."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.raw = load_raw_tables(RAW_DIR)
        cls.cleaned = clean_all_tables(cls.raw)
        cls.rop = pd.read_csv(PROCESSED_DIR / "mart_inventory_rop.csv")
        cls.hand_check = pd.read_csv(PROCESSED_DIR / "hand_check_10_items.csv")
        cls.sales_clean = pd.read_csv(PROCESSED_DIR / "fact_daily_sales.csv")

    def test_01_raw_schema_loading(self) -> None:
        self.assertEqual(set(self.raw.keys()), {
            "warehouses", "suppliers", "products",
            "inventory_snapshots", "daily_sales", "purchase_orders"
        })
        self.assertEqual(len(self.raw["products"]), 120)
        self.assertEqual(len(self.raw["warehouses"]), 4)

    def test_02_missing_directory_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            load_raw_tables(PROJECT_ROOT / "data" / "does_not_exist")

    def test_03_duplicate_sale_removal(self) -> None:
        self.assertEqual(self.cleaned.daily_sales["sale_id"].duplicated().sum(), 0)
        self.assertLess(
            self.cleaned.cleaning_summary["dedup_sales_rows"],
            self.cleaned.cleaning_summary["raw_sales_rows"],
        )

    def test_04_null_and_negative_sales_dropped(self) -> None:
        self.assertEqual(self.cleaned.daily_sales["units_sold"].isna().sum(), 0)
        self.assertTrue((self.cleaned.daily_sales["units_sold"] > 0).all())

    def test_05_mixed_date_parsing(self) -> None:
        s = pd.Series(["2025-01-15", "25/12/2025", "2025-07-04"])
        parsed = parse_mixed_dates(s)
        self.assertEqual(parsed.isna().sum(), 0)
        self.assertEqual(parsed.dt.strftime("%Y-%m-%d").tolist(), ["2025-01-15", "2025-12-25", "2025-07-04"])

    def test_06_negative_stock_clamped_and_flagged(self) -> None:
        inv = self.cleaned.inventory_snapshots
        self.assertTrue((inv["on_hand_qty"] >= 0).all())
        self.assertEqual(int(inv["negative_stock_corrected_flag"].sum()), 4)

    def test_07_null_warehouse_id_dropped(self) -> None:
        inv = self.cleaned.inventory_snapshots
        self.assertEqual(inv["warehouse_id"].isna().sum(), 0)

    def test_08_zero_sales_items_handling(self) -> None:
        zero_rows = self.rop[self.rop["is_zero_sales"] == 1]
        self.assertEqual(len(zero_rows), 24)  # 6 zero-sales SKUs * 4 warehouses
        self.assertTrue((zero_rows["avg_daily_demand"] == 0.0).all())
        self.assertTrue((zero_rows["reorder_point"] == 0).all())
        self.assertTrue((zero_rows["stock_cover_days"] == 999.0).all())
        self.assertTrue((zero_rows["stock_status"] == "DEAD_STOCK").all())

    def test_09_lead_time_variation_impact_on_rop(self) -> None:
        sup_low_var = self.cleaned.suppliers.copy()
        sup_high_var = self.cleaned.suppliers.copy()
        sup_low_var["lead_time_std_days"] = 0.5
        sup_high_var["lead_time_std_days"] = 5.0
        # Force fallback to supplier lead-time by passing empty POs
        empty_po = self.cleaned.purchase_orders.iloc[0:0].copy()
        rop_low = compute_rop_and_stockout_metrics(
            self.cleaned.products, sup_low_var, self.cleaned.warehouses,
            self.cleaned.inventory_snapshots, self.cleaned.daily_sales, empty_po,
        )
        rop_high = compute_rop_and_stockout_metrics(
            self.cleaned.products, sup_high_var, self.cleaned.warehouses,
            self.cleaned.inventory_snapshots, self.cleaned.daily_sales, empty_po,
        )
        self.assertTrue((rop_high["reorder_point"] >= rop_low["reorder_point"]).all())
        self.assertGreater(rop_high["reorder_point"].sum(), rop_low["reorder_point"].sum())

    def test_10_hand_check_10_items_exact_math(self) -> None:
        self.assertEqual(len(self.hand_check), 10)
        z = 1.65
        for _, row in self.hand_check.iterrows():
            d_bar = float(row["avg_daily_demand"])
            s_d = float(row["std_daily_demand"])
            l_bar = float(row["effective_lead_time_days"])
            s_l = float(row["effective_lead_time_std"])
            if d_bar == 0:
                expected_ss = 0
                expected_rop = 0
            else:
                expected_ss = math.ceil(z * math.sqrt((l_bar * (s_d ** 2)) + ((d_bar ** 2) * (s_l ** 2))))
                expected_rop = math.ceil((d_bar * l_bar) + expected_ss)
            self.assertAlmostEqual(int(row["safety_stock"]), expected_ss, delta=1)
            self.assertAlmostEqual(int(row["reorder_point"]), expected_rop, delta=1)

    def test_11_python_vs_sql_reconciliation(self) -> None:
        recon = run_reconciliation_queries(PROCESSED_DIR / "inventory_analytics.db")
        self.assertEqual(recon["sql_sales_rows"], len(self.sales_clean))
        self.assertEqual(recon["sql_total_units_sold"], int(self.sales_clean["units_sold"].sum()))
        self.assertAlmostEqual(
            recon["sql_total_net_revenue"], float(self.sales_clean["net_revenue"].sum()), places=1
        )
        self.assertEqual(recon["sql_inv_rows"], len(self.rop))
        self.assertAlmostEqual(
            recon["sql_total_inventory_value"], float(self.rop["inventory_value"].sum()), places=1
        )
        self.assertEqual(recon["sql_stockout_count"], int(self.rop["is_stock_out"].sum()))

    def test_12_stock_out_flag_accuracy(self) -> None:
        zero_stock = self.rop[(self.rop["on_hand_qty"] == 0) & (self.rop["is_zero_sales"] == 0)]
        self.assertGreater(len(zero_stock), 0)
        self.assertTrue((zero_stock["is_stock_out"] == 1).all())
        self.assertTrue((zero_stock["stock_status"] == "OUT_OF_STOCK").all())


if __name__ == "__main__":
    unittest.main(verbosity=2)
