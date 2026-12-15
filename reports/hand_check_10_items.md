# 10-Item Reorder Point (ROP) Hand-Check Verification

Formulas verified at **95% Service Level ($Z = 1.65$)** over a **365-day** window:

- $\text{Safety Stock} = \lceil Z \times \sqrt{(\bar{L} \times \sigma_D^2) + (\bar{D}^2 \times \sigma_L^2)} \rceil$
- $\text{ROP} = \lceil (\bar{D} \times \bar{L}) + \text{Safety Stock} \rceil$
- $\text{Stock Cover Days} = \frac{\text{On-Hand Qty}}{\bar{D}}$ (set to `999.0` when $\bar{D} = 0$)

| Product ID | Warehouse | On Hand | Annual Sold | $\bar{D}$ | $\sigma_D$ | $\bar{L}$ | $\sigma_L$ | Safety Stock | ROP | Cover Days | Status |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PRD-0074 | WH-W01 | 0 | 282 | 0.7726 | 2.3315 | 12.67 | 3.30 | 15 | 25 | 0.0 | `OUT_OF_STOCK` |
| PRD-0045 | WH-W01 | 0 | 399 | 1.0932 | 2.8702 | 5.50 | 1.50 | 12 | 19 | 0.0 | `OUT_OF_STOCK` |
| PRD-0047 | WH-W01 | 16 | 334 | 0.9151 | 2.8738 | 17.50 | 1.50 | 20 | 37 | 17.5 | `CRITICAL_REORDER` |
| PRD-0079 | WH-N01 | 7 | 322 | 0.8822 | 2.5124 | 14.00 | 2.53 | 16 | 29 | 7.9 | `CRITICAL_REORDER` |
| PRD-0047 | WH-E01 | 23 | 373 | 1.0219 | 2.8972 | 17.00 | 1.27 | 20 | 38 | 22.5 | `REORDER_NOW` |
| PRD-0088 | WH-S01 | 24 | 358 | 0.9808 | 2.5626 | 13.50 | 1.50 | 16 | 30 | 24.5 | `REORDER_NOW` |
| PRD-0079 | WH-S01 | 31 | 395 | 1.0822 | 2.8272 | 12.00 | 1.00 | 17 | 30 | 28.6 | `HEALTHY` |
| PRD-0090 | WH-N01 | 54 | 446 | 1.2219 | 3.2228 | 16.50 | 0.50 | 22 | 43 | 44.2 | `HEALTHY` |
| PRD-0117 | WH-S01 | 104 | 0 | 0.0000 | 0.0000 | 6.00 | 3.86 | 0 | 0 | 999.0 | `DEAD_STOCK` |
| PRD-0115 | WH-W01 | 85 | 0 | 0.0000 | 0.0000 | 3.50 | 0.50 | 0 | 0 | 999.0 | `DEAD_STOCK` |
