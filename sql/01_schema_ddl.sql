-- ============================================================================
-- 01_schema_ddl.sql
-- Oracle Database Normalized Relational Schema for Inventory & Stock-Out Analysis
-- ============================================================================

-- Dimension: Warehouses
CREATE TABLE dim_warehouses (
    warehouse_id     VARCHAR2(15)   PRIMARY KEY,
    warehouse_name   VARCHAR2(100)  NOT NULL,
    region           VARCHAR2(30)   NOT NULL,
    city             VARCHAR2(50)   NOT NULL,
    capacity_units   NUMBER(12)     NOT NULL CHECK (capacity_units > 0)
);

-- Dimension: Suppliers
CREATE TABLE dim_suppliers (
    supplier_id          VARCHAR2(15)   PRIMARY KEY,
    supplier_name        VARCHAR2(120)  NOT NULL,
    region               VARCHAR2(30)   NOT NULL,
    city                 VARCHAR2(50)   NOT NULL,
    avg_lead_time_days   NUMBER(6,2)    NOT NULL CHECK (avg_lead_time_days > 0),
    lead_time_std_days   NUMBER(6,2)    DEFAULT 0 CHECK (lead_time_std_days >= 0),
    reliability_score    NUMBER(5,3)    NOT NULL CHECK (reliability_score BETWEEN 0 AND 1)
);

-- Dimension: Products
CREATE TABLE dim_products (
    product_id         VARCHAR2(15)   PRIMARY KEY,
    sku_code           VARCHAR2(30)   NOT NULL UNIQUE,
    product_name       VARCHAR2(150)  NOT NULL,
    category           VARCHAR2(60)   NOT NULL,
    sub_category       VARCHAR2(60)   NOT NULL,
    supplier_id        VARCHAR2(15)   NOT NULL,
    unit_cost          NUMBER(10,2)   NOT NULL CHECK (unit_cost > 0),
    unit_price         NUMBER(10,2)   NOT NULL CHECK (unit_price > 0),
    reorder_cost       NUMBER(10,2)   NOT NULL CHECK (reorder_cost >= 0),
    holding_cost_rate  NUMBER(5,3)    NOT NULL CHECK (holding_cost_rate > 0),
    CONSTRAINT fk_products_supplier FOREIGN KEY (supplier_id) REFERENCES dim_suppliers(supplier_id)
);

-- Fact: Inventory Snapshots
CREATE TABLE fact_inventory_snapshots (
    snapshot_date                  DATE          NOT NULL,
    product_id                     VARCHAR2(15)  NOT NULL,
    warehouse_id                   VARCHAR2(15)  NOT NULL,
    on_hand_qty                    NUMBER(10)    NOT NULL CHECK (on_hand_qty >= 0),
    reserved_qty                   NUMBER(10)    DEFAULT 0 CHECK (reserved_qty >= 0),
    in_transit_qty                 NUMBER(10)    DEFAULT 0 CHECK (in_transit_qty >= 0),
    available_qty                  NUMBER(10)    DEFAULT 0 CHECK (available_qty >= 0),
    last_restock_date              DATE,
    negative_stock_corrected_flag  NUMBER(1)     DEFAULT 0 CHECK (negative_stock_corrected_flag IN (0, 1)),
    CONSTRAINT pk_fact_inventory PRIMARY KEY (product_id, warehouse_id),
    CONSTRAINT fk_inv_product FOREIGN KEY (product_id) REFERENCES dim_products(product_id),
    CONSTRAINT fk_inv_warehouse FOREIGN KEY (warehouse_id) REFERENCES dim_warehouses(warehouse_id)
);

-- Fact: Daily Sales
CREATE TABLE fact_daily_sales (
    sale_id           VARCHAR2(20)   PRIMARY KEY,
    sale_date         DATE           NOT NULL,
    product_id        VARCHAR2(15)   NOT NULL,
    warehouse_id      VARCHAR2(15)   NOT NULL,
    units_sold        NUMBER(10)     NOT NULL CHECK (units_sold > 0),
    unit_price        NUMBER(10,2)   NOT NULL CHECK (unit_price > 0),
    discount_pct      NUMBER(5,3)    DEFAULT 0 CHECK (discount_pct BETWEEN 0 AND 1),
    gross_revenue     NUMBER(12,2)   NOT NULL,
    net_revenue       NUMBER(12,2)   NOT NULL,
    customer_segment  VARCHAR2(30)   NOT NULL,
    channel           VARCHAR2(30)   NOT NULL,
    sale_year_month   VARCHAR2(7)    NOT NULL,
    CONSTRAINT fk_sales_product FOREIGN KEY (product_id) REFERENCES dim_products(product_id),
    CONSTRAINT fk_sales_warehouse FOREIGN KEY (warehouse_id) REFERENCES dim_warehouses(warehouse_id)
);

-- Fact: Purchase Orders
CREATE TABLE fact_purchase_orders (
    po_id                    VARCHAR2(20)  PRIMARY KEY,
    product_id               VARCHAR2(15)  NOT NULL,
    supplier_id              VARCHAR2(15)  NOT NULL,
    warehouse_id             VARCHAR2(15)  NOT NULL,
    order_date               DATE          NOT NULL,
    expected_date            DATE          NOT NULL,
    received_date            DATE          NOT NULL,
    ordered_qty              NUMBER(10)    NOT NULL CHECK (ordered_qty > 0),
    received_qty             NUMBER(10)    NOT NULL CHECK (received_qty >= 0),
    po_status                VARCHAR2(20)  NOT NULL,
    expected_lead_time_days  NUMBER(6)     NOT NULL,
    actual_lead_time_days    NUMBER(6)     NOT NULL,
    lead_time_variance_days  NUMBER(6)     NOT NULL,
    on_time_flag             NUMBER(1)     CHECK (on_time_flag IN (0, 1)),
    in_full_flag             NUMBER(1)     CHECK (in_full_flag IN (0, 1)),
    otif_flag                NUMBER(1)     CHECK (otif_flag IN (0, 1)),
    CONSTRAINT fk_po_product FOREIGN KEY (product_id) REFERENCES dim_products(product_id),
    CONSTRAINT fk_po_supplier FOREIGN KEY (supplier_id) REFERENCES dim_suppliers(supplier_id),
    CONSTRAINT fk_po_warehouse FOREIGN KEY (warehouse_id) REFERENCES dim_warehouses(warehouse_id)
);

-- Operational Alert Log populated by PL/SQL procedure sp_check_stock_alerts
CREATE TABLE stock_alert_log (
    alert_id             NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    alert_timestamp      TIMESTAMP     DEFAULT SYSTIMESTAMP NOT NULL,
    product_id           VARCHAR2(15)  NOT NULL,
    warehouse_id         VARCHAR2(15)  NOT NULL,
    on_hand_qty          NUMBER(10)    NOT NULL,
    reorder_point        NUMBER(10)    NOT NULL,
    safety_stock         NUMBER(10)    NOT NULL,
    stock_cover_days     NUMBER(8,1)   NOT NULL,
    alert_severity       VARCHAR2(25)  NOT NULL,
    suggested_order_qty  NUMBER(10)    NOT NULL
);

-- Performance Indexes
CREATE INDEX idx_sales_date_prod ON fact_daily_sales (sale_date, product_id, warehouse_id);
CREATE INDEX idx_sales_month ON fact_daily_sales (sale_year_month);
CREATE INDEX idx_po_supplier ON fact_purchase_orders (supplier_id, order_date);
CREATE INDEX idx_alert_severity ON stock_alert_log (alert_severity, alert_timestamp);
