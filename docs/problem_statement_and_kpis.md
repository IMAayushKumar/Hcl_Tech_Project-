# Problem Statement & KPI Definitions — Inventory and Stock-Out Analysis

## 1. Business Problem
Multi-warehouse retail operations frequently suffer from two costly extremes simultaneously:
1. **Stock-Outs & Under-Stocking**: Fast-moving SKUs run out of stock due to demand spikes or supplier lead-time variability, causing immediate lost sales and customer churn.
2. **Dead Stock & Over-Stocking**: Zero-sales or slow-moving SKUs tie up working capital and warehouse capacity.

This project builds an end-to-end analytics pipeline (Python -> Oracle SQL/PLSQL -> Power BI) to compute dynamic **Reorder Points (ROP)**, **Safety Stock**, **Stock Cover Days**, and automated **Stock-Out Alerts**.

## 2. Key Performance Indicators (KPIs)

| KPI | Formula / Definition | Business Purpose |
|---|---|---|
| **Average Daily Demand ($\bar{D}$)** | $\frac{\text{Total Units Sold}}{365}$ | Baseline daily consumption rate across the full year |
| **Safety Stock ($SS$)** | $\lceil Z \times \sqrt{(\bar{L} \cdot \sigma_D^2) + (\bar{D}^2 \cdot \sigma_L^2)} \rceil$ ($Z=1.65$) | Buffer stock protecting against 95% of demand & lead-time shocks |
| **Reorder Point (ROP)** | $\lceil (\bar{D} \times \bar{L}) + SS \rceil$ | Inventory threshold that triggers a replenishment purchase order |
| **Economic Order Quantity (EOQ)** | $\lceil \sqrt{\frac{2 \times D_{\text{annual}} \times S}{H}} \rceil$ | Cost-optimal replenishment order size |
| **Stock Cover Days** | $\frac{\text{On-Hand Qty}}{\bar{D}}$ (`999.0` if $\bar{D}=0$) | Days of demand remaining at current stock levels |
| **Stock-Out Rate (%)** | $\frac{\text{Count}(\text{On-Hand} = 0)}{\text{Total SKU-Warehouse Pairs}} \times 100$ | Share of inventory positions completely out of stock |
| **Daily Revenue at Risk** | $\sum (\bar{D} \times \text{Unit Price})$ for `OUT_OF_STOCK` & `CRITICAL_REORDER` | Estimated daily revenue exposed to stock-outs |
| **Supplier OTIF (%)** | $\frac{\text{POs Received On-Time AND In-Full}}{\text{Total POs}} \times 100$ | Supplier delivery reliability scorecard |
