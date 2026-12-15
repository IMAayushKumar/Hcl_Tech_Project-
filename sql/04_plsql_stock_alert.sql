-- ============================================================================
-- 04_plsql_stock_alert.sql
-- PL/SQL Function, Stored Procedure, and Trigger for Automated Stock Alerts
-- ============================================================================

-- 1. PL/SQL Function: Calculate Reorder Point (ROP) with Demand & Lead-Time Variability
CREATE OR REPLACE FUNCTION fn_calc_reorder_point (
    p_avg_daily_demand  IN NUMBER,
    p_std_daily_demand  IN NUMBER,
    p_avg_lead_time     IN NUMBER,
    p_std_lead_time     IN NUMBER,
    p_z_score           IN NUMBER DEFAULT 1.65
) RETURN NUMBER
IS
    v_combined_var   NUMBER;
    v_safety_stock   NUMBER;
    v_rop            NUMBER;
BEGIN
    IF NVL(p_avg_daily_demand, 0) <= 0 THEN
        RETURN 0;
    END IF;

    v_combined_var := (NVL(p_avg_lead_time, 1) * POWER(NVL(p_std_daily_demand, 0), 2))
                    + (POWER(p_avg_daily_demand, 2) * POWER(NVL(p_std_lead_time, 0), 2));

    v_safety_stock := CEIL(NVL(p_z_score, 1.65) * SQRT(GREATEST(v_combined_var, 0)));
    v_rop          := CEIL((p_avg_daily_demand * NVL(p_avg_lead_time, 1)) + v_safety_stock);

    RETURN v_rop;
END fn_calc_reorder_point;
/

-- 2. PL/SQL Stored Procedure: Scan Inventory & Log Stock-Out / Reorder Alerts
CREATE OR REPLACE PROCEDURE sp_check_stock_alerts (
    p_warehouse_id IN VARCHAR2 DEFAULT NULL,
    p_z_score      IN NUMBER   DEFAULT 1.65
)
IS
    CURSOR c_inv_risk IS
        WITH daily_agg AS (
            SELECT
                product_id,
                warehouse_id,
                sale_date,
                SUM(units_sold) AS daily_units
            FROM fact_daily_sales
            GROUP BY product_id, warehouse_id, sale_date
        ),
        demand_stats AS (
            SELECT
                product_id,
                warehouse_id,
                SUM(daily_units) / 365.0 AS avg_daily_demand,
                SQRT(GREATEST((SUM(POWER(daily_units, 2)) / 365.0) - POWER(SUM(daily_units) / 365.0, 2), 0)) AS std_daily_demand
            FROM daily_agg
            GROUP BY product_id, warehouse_id
        )
        SELECT
            i.product_id,
            i.warehouse_id,
            i.on_hand_qty,
            i.in_transit_qty,
            NVL(d.avg_daily_demand, 0) AS avg_daily_demand,
            NVL(d.std_daily_demand, 0) AS std_daily_demand,
            s.avg_lead_time_days,
            s.lead_time_std_days
        FROM fact_inventory_snapshots i
        JOIN dim_products p   ON i.product_id  = p.product_id
        JOIN dim_suppliers s  ON p.supplier_id = s.supplier_id
        LEFT JOIN demand_stats d
          ON i.product_id = d.product_id AND i.warehouse_id = d.warehouse_id
        WHERE (p_warehouse_id IS NULL OR i.warehouse_id = p_warehouse_id);

    v_rop          NUMBER;
    v_safety       NUMBER;
    v_cover_days   NUMBER;
    v_severity     VARCHAR2(25);
    v_suggest_qty  NUMBER;
    v_alert_count  NUMBER := 0;
BEGIN
    FOR rec IN c_inv_risk LOOP
        v_rop := fn_calc_reorder_point(
            rec.avg_daily_demand,
            rec.std_daily_demand,
            rec.avg_lead_time_days,
            rec.lead_time_std_days,
            p_z_score
        );
        v_safety := GREATEST(v_rop - ROUND(rec.avg_daily_demand * rec.avg_lead_time_days), 0);

        IF rec.avg_daily_demand > 0 THEN
            v_cover_days := ROUND(rec.on_hand_qty / rec.avg_daily_demand, 1);
        ELSE
            v_cover_days := 999.0;
        END IF;

        IF rec.avg_daily_demand > 0 AND rec.on_hand_qty <= v_rop THEN
            v_severity := CASE
                WHEN rec.on_hand_qty = 0 THEN 'OUT_OF_STOCK'
                WHEN rec.on_hand_qty <= CEIL(v_rop * 0.5) THEN 'CRITICAL_REORDER'
                ELSE 'REORDER_NOW'
            END;

            v_suggest_qty := GREATEST(v_rop - rec.on_hand_qty - rec.in_transit_qty, 0);

            INSERT INTO stock_alert_log (
                product_id, warehouse_id, on_hand_qty, reorder_point,
                safety_stock, stock_cover_days, alert_severity, suggested_order_qty
            ) VALUES (
                rec.product_id, rec.warehouse_id, rec.on_hand_qty, v_rop,
                v_safety, v_cover_days, v_severity, v_suggest_qty
            );
            v_alert_count := v_alert_count + 1;
        END IF;
    END LOOP;

    COMMIT;
    DBMS_OUTPUT.PUT_LINE('sp_check_stock_alerts completed. Alerts logged: ' || v_alert_count);
EXCEPTION
    WHEN OTHERS THEN
        ROLLBACK;
        DBMS_OUTPUT.PUT_LINE('Error in sp_check_stock_alerts: ' || SQLERRM);
        RAISE;
END sp_check_stock_alerts;
/

-- 3. PL/SQL Trigger: Guard against negative on-hand stock updates
CREATE OR REPLACE TRIGGER trg_inventory_negative_guard
BEFORE INSERT OR UPDATE ON fact_inventory_snapshots
FOR EACH ROW
BEGIN
    IF :NEW.on_hand_qty < 0 THEN
        RAISE_APPLICATION_ERROR(-20001, 'on_hand_qty cannot be negative.');
    END IF;
END;
/
