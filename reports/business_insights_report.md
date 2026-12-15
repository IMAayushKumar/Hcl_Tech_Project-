# Inventory & Stock-Out Analysis — Business Insights Report

> **Dataset Note**: Analysis is based on a deterministic synthetic retail & supply-chain dataset (`seed=42`, 2025 full year) created to model real-world multi-warehouse operations.

## 1. Executive Summary

- **Annual Net Revenue**: **$11,502,420.48** across **87,290 units** sold (20,062 clean transactions).
- **Total On-Hand Inventory Value**: **$593,282.91** across 477 SKU-Warehouse combinations.
- **Stock-Out Exposure**: **58** SKU-Warehouse pairs are at zero stock (`OUT_OF_STOCK`), and **293** pairs are at or below their Reorder Point (`ROP`), creating **$12,478.54/day** in immediate revenue at risk.
- **Dead Stock Capital**: **24** SKU-Warehouse pairs have zero annual sales while holding **$128,331.25** in tied-up working capital.
- **Supplier Delivery Reliability**: Average actual lead time is **9.86 days** with an On-Time In-Full (**OTIF**) rate of **54.22%**.

## 2. Category Performance & Stock-Out Risk

| Category | Annual Net Revenue | Inventory Value | Stock-Outs | Below ROP |
|---|---:|---:|---:|---:|
| Apparel | $3,143,584.14 | $119,271.89 | 12 | 60 |
| FMCG & Groceries | $2,867,535.01 | $127,528.41 | 12 | 56 |
| Home & Kitchen | $2,073,689.28 | $85,132.18 | 7 | 62 |
| Electronics | $1,921,790.91 | $68,244.26 | 16 | 66 |
| Health & Personal Care | $1,448,097.00 | $193,106.17 | 11 | 49 |

## 3. Regional Warehouse Exposure

| Warehouse | Region | Inventory Value | Stock-Outs | Below ROP |
|---|---|---:|---:|---:|
| WH-N01 | North | $134,803.64 | 18 | 75 |
| WH-S01 | South | $156,118.56 | 17 | 78 |
| WH-E01 | East | $141,026.42 | 14 | 72 |
| WH-W01 | West | $161,334.29 | 9 | 68 |

## 4. Top 5 High-Risk SKU-Warehouse Pairs (Daily Revenue at Risk)

| Product ID | Product Name | Warehouse | On Hand | ROP | Status | Daily Rev at Risk | Suggested Order Qty |
|---|---|---|---:|---:|---|---:|---:|
| PRD-0047 | Running Shoes V5 | WH-W01 | 16 | 37 | `CRITICAL_REORDER` | $231.26 | 28 |
| PRD-0074 | Cold Brew Pack V1 | WH-N01 | 4 | 31 | `CRITICAL_REORDER` | $223.77 | 35 |
| PRD-0079 | Cold Brew Pack V2 | WH-N01 | 7 | 29 | `CRITICAL_REORDER` | $221.42 | 22 |
| PRD-0047 | Running Shoes V5 | WH-N01 | 9 | 32 | `CRITICAL_REORDER` | $198.02 | 26 |
| PRD-0074 | Cold Brew Pack V1 | WH-S01 | 13 | 29 | `CRITICAL_REORDER` | $191.98 | 33 |

## 5. Python vs. SQL Reconciliation Check

- Python Sales Rows: `20,062` | SQL Sales Rows: `20,062`
- Python Net Revenue: `$11,502,420.48` | SQL Net Revenue: `$11,502,420.48`
- Python Stock-Outs: `58` | SQL Stock-Outs: `58`
- Python Below-ROP: `293` | SQL Below-ROP: `293`

## 6. Actionable Recommendations

1. **Immediate Replenishment**: Trigger emergency purchase orders for the **293** below-ROP SKU-Warehouse pairs (prioritizing Class A items), protecting **$12,478.54/day** in revenue.
2. **Liquidate Dead Stock**: Run clearance promotions or vendor returns on the **24** zero-sales inventory positions to unlock **$128,331.25** in working capital.
3. **Supplier SLA Enforcement**: Address suppliers below 85% OTIF and incorporate observed `po_std_lead_time` into dynamic safety stock buffers.
4. **Automated PL/SQL Alerting**: Schedule `sp_check_stock_alerts` daily in Oracle to populate `stock_alert_log` before stock reaches zero.

## 7. Limitations & Future Scope

- Current demand model assumes stationary daily demand across the 365-day window; seasonal Q4 uplift should use rolling 30/60-day weighted averages in future iterations.
- Dataset is synthetic (`seed=42`); connecting live ERP/WMS feeds via Oracle GoldenGate or REST APIs is the next production step.
