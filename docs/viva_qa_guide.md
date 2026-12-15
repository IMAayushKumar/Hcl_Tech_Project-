# Viva & Interview Q&A Guide — Inventory & Stock-Out Analysis

1. **What is Reorder Point (ROP) and how did you calculate it?**
   - $\text{ROP} = \lceil (\bar{D} \times \bar{L}) + \text{Safety Stock} \rceil$, where $\bar{D}$ is average daily demand and $\bar{L}$ is average supplier lead time.
2. **Why does your Safety Stock formula include both $\sigma_D$ and $\sigma_L$?**
   - In real supply chains, both customer demand ($\sigma_D$) and supplier delivery time ($\sigma_L$) fluctuate. Using $\text{Safety Stock} = Z \times \sqrt{(\bar{L} \cdot \sigma_D^2) + (\bar{D}^2 \cdot \sigma_L^2)}$ at $Z=1.65$ protects 95% of replenishment cycles against both risks.
3. **How did you handle zero-sales items?**
   - Items with 0 sales over 365 days have $\bar{D} = 0$, $\text{ROP} = 0$, `stock_cover_days = 999.0`, and are flagged as `DEAD_STOCK` if `on_hand_qty > 0` (24 SKU-Warehouse pairs holding \$128,331.25).
4. **How did you handle negative stock or dirty data?**
   - `cleaner.py` deduplicates IDs, parses mixed date formats (`YYYY-MM-DD` and `DD/MM/YYYY`), drops invalid/null sales, clamps negative `on_hand_qty` to `0` with `negative_stock_corrected_flag = 1`, and logs all anomalies to `data/processed/quarantined_records.csv`.
5. **What does the PL/SQL procedure `sp_check_stock_alerts` do?**
   - It joins inventory, products, suppliers, and demand statistics, calls `fn_calc_reorder_point`, classifies severity (`OUT_OF_STOCK`, `CRITICAL_REORDER`, `REORDER_NOW`), and inserts actionable alerts into `stock_alert_log`.
6. **How did you verify accuracy across Python and SQL?**
   - `tests/test_pipeline.py` runs 12 automated tests including a 10-item hand-check math verification and exact reconciliation of row counts, net revenue, inventory value, and stock-out counts against SQL queries.
