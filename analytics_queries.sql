-- OTC Analytics Data Mart - KPI queries (SQLite)
-- Run against otc_mart.db, built by: python3 etl_build_mart.py
-- Source data is SYNTHETIC/SAMPLE. Cancelled orders are excluded from all
-- operational KPIs; rejected rows (see output/dq_report.csv) never reach the facts.
-- Queries are separated by "-- Qn:" markers; run_kpis.py executes them in order.

-- Q1: Order fill rate - delivered qty / ordered qty, non-cancelled orders
SELECT
  ROUND(100.0 * (SELECT SUM(delivered_qty) FROM fact_deliveries)
        / (SELECT SUM(ordered_qty) FROM fact_sales_orders WHERE is_cancelled = 0), 2) AS fill_rate_pct,
  (SELECT SUM(delivered_qty) FROM fact_deliveries) AS delivered_qty,
  (SELECT SUM(ordered_qty) FROM fact_sales_orders WHERE is_cancelled = 0) AS ordered_qty;

-- Q2: On-time delivery rate - delivery lines on or before the requested delivery date
SELECT
  ROUND(100.0 * SUM(CASE WHEN delivery_date <= requested_delivery_date THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct,
  SUM(CASE WHEN delivery_date <= requested_delivery_date THEN 1 ELSE 0 END) AS on_time_lines,
  COUNT(*) AS delivery_lines
FROM fact_deliveries;

-- Q3: Billing accuracy - billed qty vs delivered qty on billed delivery lines
SELECT
  ROUND(100.0 * SUM(b.billed_qty) / SUM(d.delivered_qty), 2) AS billing_accuracy_pct,
  SUM(b.billed_qty) AS billed_qty,
  SUM(d.delivered_qty) AS delivered_qty_on_billed_lines,
  SUM(CASE WHEN b.billed_qty <> d.delivered_qty THEN 1 ELSE 0 END) AS mismatched_lines
FROM fact_billing b
JOIN fact_deliveries d ON d.delivery_id = b.delivery_id;

-- Q4: Average order cycle time - order date to delivery date, in days
SELECT
  ROUND(AVG(cycle_days), 2) AS avg_cycle_days,
  MIN(cycle_days) AS min_cycle_days,
  MAX(cycle_days) AS max_cycle_days
FROM fact_deliveries;

-- Q5: Net sales (billed) by sales org and plant
SELECT
  sales_org,
  plant,
  COUNT(*) AS billing_lines,
  SUM(billed_qty) AS billed_qty,
  ROUND(SUM(net_value_usd), 2) AS net_sales_usd
FROM fact_billing
GROUP BY sales_org, plant
ORDER BY net_sales_usd DESC;

-- Q6: Top 5 customers by net sales (billed)
SELECT
  b.customer_id,
  c.customer_name,
  ROUND(SUM(b.net_value_usd), 2) AS net_sales_usd,
  COUNT(DISTINCT b.order_id) AS billed_orders
FROM fact_billing b
JOIN dim_customer c ON c.customer_id = b.customer_id
GROUP BY b.customer_id, c.customer_name
ORDER BY net_sales_usd DESC
LIMIT 5;

-- Q7: Open orders not yet billed - ordered value with no billing document
-- (covers orders with no delivery yet and delivered-but-not-billed items)
SELECT
  f.order_id,
  f.customer_id,
  f.order_status,
  COUNT(*) AS open_items,
  ROUND(SUM(f.net_value_usd), 2) AS open_order_value_usd
FROM fact_sales_orders f
LEFT JOIN fact_billing b ON b.order_id = f.order_id AND b.item_no = f.item_no
WHERE b.billing_id IS NULL AND f.is_cancelled = 0
GROUP BY f.order_id, f.customer_id, f.order_status
ORDER BY open_order_value_usd DESC;
