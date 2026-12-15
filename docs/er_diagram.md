# Entity-Relationship & Star-Schema Diagram

```mermaid
erDiagram
    DIM_SUPPLIERS ||--o{ DIM_PRODUCTS : supplies
    DIM_SUPPLIERS ||--o{ FACT_PURCHASE_ORDERS : fulfills
    DIM_PRODUCTS ||--o{ FACT_INVENTORY_SNAPSHOTS : tracked_in
    DIM_PRODUCTS ||--o{ FACT_DAILY_SALES : sold_in
    DIM_PRODUCTS ||--o{ FACT_PURCHASE_ORDERS : ordered_in
    DIM_WAREHOUSES ||--o{ FACT_INVENTORY_SNAPSHOTS : stores
    DIM_WAREHOUSES ||--o{ FACT_DAILY_SALES : fulfills_from
    DIM_WAREHOUSES ||--o{ FACT_PURCHASE_ORDERS : receives

    DIM_SUPPLIERS {
        varchar supplier_id PK
        varchar supplier_name
        varchar region
        number avg_lead_time_days
        number lead_time_std_days
        number reliability_score
    }
    DIM_WAREHOUSES {
        varchar warehouse_id PK
        varchar warehouse_name
        varchar region
        varchar city
        number capacity_units
    }
    DIM_PRODUCTS {
        varchar product_id PK
        varchar sku_code
        varchar product_name
        varchar category
        varchar supplier_id FK
        number unit_cost
        number unit_price
    }
    FACT_INVENTORY_SNAPSHOTS {
        varchar product_id PK,FK
        varchar warehouse_id PK,FK
        date snapshot_date
        number on_hand_qty
        number reserved_qty
        number in_transit_qty
        number available_qty
    }
    FACT_DAILY_SALES {
        varchar sale_id PK
        date sale_date
        varchar product_id FK
        varchar warehouse_id FK
        number units_sold
        number net_revenue
    }
    FACT_PURCHASE_ORDERS {
        varchar po_id PK
        varchar product_id FK
        varchar supplier_id FK
        varchar warehouse_id FK
        date order_date
        date expected_date
        date received_date
        number otif_flag
    }
```
