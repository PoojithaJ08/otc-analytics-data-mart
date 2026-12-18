#!/usr/bin/env python3
"""OTC Analytics Data Mart - ETL build (standard library only).

Reads SYNTHETIC/SAMPLE SAP-style Order-to-Cash extracts from sample_input/,
loads staging tables in SQLite, builds a star schema (dimensions + facts),
runs data-quality checks (issues are reported, never silently dropped),
and writes a reconciliation summary and DQ report to output/.

Run:  python3 etl_build_mart.py        (builds otc_mart.db, generated locally)
Then: python3 run_kpis.py              (KPI results + Power BI-ready CSVs)
"""
import csv
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
IN = os.path.join(BASE, "sample_input")
OUT = os.path.join(BASE, "output")
DB = os.path.join(BASE, "otc_mart.db")

FILES = {
    "customers": "customers.csv",
    "materials": "materials.csv",
    "sales_orders": "sales_orders.csv",
    "sales_order_items": "sales_order_items.csv",
    "deliveries": "deliveries.csv",
    "billing": "billing.csv",
}


def read_csv(name):
    with open(os.path.join(IN, FILES[name]), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    os.makedirs(OUT, exist_ok=True)
    if os.path.exists(DB):
        os.remove(DB)
    data = {k: read_csv(k) for k in FILES}
    counts = {k: len(v) for k, v in data.items()}

    con = sqlite3.connect(DB)
    cur = con.cursor()

    # ---------- staging (1:1 with the input files) ----------
    cur.executescript(
        """
        CREATE TABLE stg_customers (customer_id TEXT, customer_name TEXT, sales_org TEXT, region TEXT, country TEXT, credit_limit_usd REAL);
        CREATE TABLE stg_materials (material_id TEXT, material_name TEXT, material_group TEXT, unit_price_usd REAL, base_uom TEXT);
        CREATE TABLE stg_sales_orders (order_id TEXT, customer_id TEXT, sales_org TEXT, plant TEXT, order_date TEXT, requested_delivery_date TEXT, order_status TEXT, currency TEXT);
        CREATE TABLE stg_sales_order_items (order_id TEXT, item_no TEXT, material_id TEXT, ordered_qty INTEGER, unit_price_usd REAL, net_value_usd REAL);
        CREATE TABLE stg_deliveries (delivery_id TEXT, order_id TEXT, item_no TEXT, delivery_date TEXT, delivered_qty INTEGER);
        CREATE TABLE stg_billing (billing_id TEXT, delivery_id TEXT, order_id TEXT, item_no TEXT, billing_date TEXT, billed_qty INTEGER, net_value_usd REAL);
        """
    )
    for row in data["customers"]:
        cur.execute("INSERT INTO stg_customers VALUES (?,?,?,?,?,?)",
                    (row["customer_id"], row["customer_name"], row["sales_org"], row["region"], row["country"], float(row["credit_limit_usd"])))
    for row in data["materials"]:
        cur.execute("INSERT INTO stg_materials VALUES (?,?,?,?,?)",
                    (row["material_id"], row["material_name"], row["material_group"], float(row["unit_price_usd"]), row["base_uom"]))
    for row in data["sales_orders"]:
        cur.execute("INSERT INTO stg_sales_orders VALUES (?,?,?,?,?,?,?,?)",
                    (row["order_id"], row["customer_id"], row["sales_org"], row["plant"], row["order_date"], row["requested_delivery_date"], row["order_status"], row["currency"]))
    for row in data["sales_order_items"]:
        cur.execute("INSERT INTO stg_sales_order_items VALUES (?,?,?,?,?,?)",
                    (row["order_id"], row["item_no"], row["material_id"], int(row["ordered_qty"]), float(row["unit_price_usd"]), float(row["net_value_usd"])))
    for row in data["deliveries"]:
        cur.execute("INSERT INTO stg_deliveries VALUES (?,?,?,?,?)",
                    (row["delivery_id"], row["order_id"], row["item_no"], row["delivery_date"], int(row["delivered_qty"])))
    for row in data["billing"]:
        cur.execute("INSERT INTO stg_billing VALUES (?,?,?,?,?,?,?)",
                    (row["billing_id"], row["delivery_id"], row["order_id"], row["item_no"], row["billing_date"], int(row["billed_qty"]), float(row["net_value_usd"])))

    # ---------- dimensions ----------
    cur.executescript(
        """
        CREATE TABLE dim_customer AS
          SELECT customer_id, customer_name, sales_org, region, country FROM stg_customers;
        CREATE TABLE dim_material AS
          SELECT material_id, material_name, material_group, unit_price_usd, base_uom FROM stg_materials;
        CREATE TABLE dim_org AS
          SELECT DISTINCT sales_org, plant FROM stg_sales_orders;
        CREATE TABLE dim_date (date_key TEXT PRIMARY KEY, year INTEGER, month INTEGER, day INTEGER);
        """
    )
    cur.execute(
        """
        WITH RECURSIVE dates(d) AS (
          SELECT MIN(d) FROM (SELECT MIN(order_date) AS d FROM stg_sales_orders
                              UNION ALL SELECT MIN(delivery_date) FROM stg_deliveries
                              UNION ALL SELECT MIN(billing_date) FROM stg_billing)
          UNION ALL
          SELECT date(d, '+1 day') FROM dates
          WHERE d < (SELECT MAX(d) FROM (SELECT MAX(order_date) AS d FROM stg_sales_orders
                              UNION ALL SELECT MAX(delivery_date) FROM stg_deliveries
                              UNION ALL SELECT MAX(billing_date) FROM stg_billing))
        )
        INSERT INTO dim_date SELECT d, CAST(strftime('%Y', d) AS INTEGER),
               CAST(strftime('%m', d) AS INTEGER), CAST(strftime('%d', d) AS INTEGER) FROM dates;
        """
    )

    # ---------- data-quality checks ----------
    dq = []  # (check, severity, detail, affected_rows)
    neg = cur.execute("SELECT COUNT(*) FROM stg_sales_order_items WHERE ordered_qty <= 0").fetchone()[0]
    if neg:
        dq.append(("non_positive_ordered_qty", "REJECT", "order items with ordered_qty <= 0 are excluded from fact_sales_orders", neg))
    orphan_del = cur.execute(
        """SELECT COUNT(*) FROM stg_deliveries d
           LEFT JOIN stg_sales_order_items i ON i.order_id = d.order_id AND i.item_no = d.item_no
           WHERE i.order_id IS NULL""").fetchone()[0]
    if orphan_del:
        dq.append(("orphan_delivery_reference", "REJECT", "deliveries with no matching sales order item are excluded from fact_deliveries", orphan_del))
    orphan_bill = cur.execute(
        """SELECT COUNT(*) FROM stg_billing b
           LEFT JOIN stg_deliveries d ON d.delivery_id = b.delivery_id
           WHERE d.delivery_id IS NULL""").fetchone()[0]
    if orphan_bill:
        dq.append(("orphan_billing_reference", "REJECT", "billing rows with no matching delivery are excluded from fact_billing", orphan_bill))
    mismatch = cur.execute(
        """SELECT COUNT(*) FROM stg_billing b JOIN stg_deliveries d ON d.delivery_id = b.delivery_id
           WHERE b.billed_qty <> d.delivered_qty""").fetchone()[0]
    if mismatch:
        dq.append(("billing_vs_delivery_qty_mismatch", "WARN", "billing rows kept; billed_qty differs from delivered_qty (see KPI 3, billing accuracy)", mismatch))
    not_billed = cur.execute(
        """SELECT COUNT(*) FROM stg_deliveries d
           LEFT JOIN stg_billing b ON b.delivery_id = d.delivery_id
           JOIN stg_sales_order_items i ON i.order_id = d.order_id AND i.item_no = d.item_no
           WHERE b.billing_id IS NULL AND i.ordered_qty > 0""").fetchone()[0]
    if not_billed:
        dq.append(("delivered_not_billed", "INFO", "valid delivered items with no billing document yet (open billing)", not_billed))
    no_delivery = cur.execute(
        """SELECT COUNT(DISTINCT o.order_id) FROM stg_sales_orders o
           LEFT JOIN stg_deliveries d ON d.order_id = o.order_id
           WHERE d.delivery_id IS NULL AND o.order_status <> 'CANCELLED'""").fetchone()[0]
    if no_delivery:
        dq.append(("open_order_no_delivery", "INFO", "non-cancelled orders with no delivery yet (open orders)", no_delivery))

    # ---------- facts ----------
    cur.executescript(
        """
        CREATE TABLE fact_sales_orders AS
          SELECT i.order_id, i.item_no, o.customer_id, i.material_id, o.sales_org, o.plant,
                 o.order_date, o.requested_delivery_date, o.order_status,
                 CASE WHEN o.order_status = 'CANCELLED' THEN 1 ELSE 0 END AS is_cancelled,
                 CASE WHEN EXISTS (SELECT 1 FROM stg_billing b
                                   WHERE b.order_id = i.order_id AND b.item_no = i.item_no)
                      THEN 1 ELSE 0 END AS is_billed,
                 i.ordered_qty, i.unit_price_usd, i.net_value_usd
          FROM stg_sales_order_items i
          JOIN stg_sales_orders o ON o.order_id = i.order_id
          WHERE i.ordered_qty > 0;

        CREATE TABLE fact_deliveries AS
          SELECT d.delivery_id, d.order_id, d.item_no, o.customer_id, i.material_id,
                 o.sales_org, o.plant, o.order_date, o.requested_delivery_date,
                 d.delivery_date, d.delivered_qty,
                 CAST(julianday(d.delivery_date) - julianday(o.requested_delivery_date) AS INTEGER) AS days_vs_requested,
                 CAST(julianday(d.delivery_date) - julianday(o.order_date) AS INTEGER) AS cycle_days
          FROM stg_deliveries d
          JOIN stg_sales_order_items i ON i.order_id = d.order_id AND i.item_no = d.item_no
          JOIN stg_sales_orders o ON o.order_id = d.order_id
          WHERE i.ordered_qty > 0;

        CREATE TABLE fact_billing AS
          SELECT b.billing_id, b.delivery_id, b.order_id, b.item_no, o.customer_id, i.material_id,
                 o.sales_org, o.plant, b.billing_date, b.billed_qty, d.delivered_qty, b.net_value_usd
          FROM stg_billing b
          JOIN stg_deliveries d ON d.delivery_id = b.delivery_id
          JOIN stg_sales_order_items i ON i.order_id = b.order_id AND i.item_no = b.item_no
          JOIN stg_sales_orders o ON o.order_id = b.order_id;
        """
    )
    loaded = {}
    for t in ("dim_customer", "dim_material", "dim_org", "dim_date",
              "fact_sales_orders", "fact_deliveries", "fact_billing"):
        loaded[t] = cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    con.commit()

    rejected_items = neg
    rejected_deliveries = orphan_del
    rejected_billing = orphan_bill
    recon_ok = (
        loaded["fact_sales_orders"] + rejected_items == counts["sales_order_items"]
        and loaded["fact_deliveries"] + rejected_deliveries == counts["deliveries"]
        and loaded["fact_billing"] + rejected_billing == counts["billing"]
        and loaded["dim_customer"] == counts["customers"]
        and loaded["dim_material"] == counts["materials"]
    )

    with open(os.path.join(OUT, "dq_report.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["check", "severity", "detail", "affected_rows"])
        w.writerows(dq)

    lines = [
        "OTC Analytics Data Mart - reconciliation summary",
        "Source data: SYNTHETIC/SAMPLE extracts in sample_input/",
        "",
        f"customers:          input {counts['customers']} = dim_customer {loaded['dim_customer']}",
        f"materials:          input {counts['materials']} = dim_material {loaded['dim_material']}",
        f"sales_orders:       input {counts['sales_orders']} headers staged",
        f"sales_order_items:  input {counts['sales_order_items']} = fact_sales_orders {loaded['fact_sales_orders']} + rejected {rejected_items}",
        f"deliveries:         input {counts['deliveries']} = fact_deliveries {loaded['fact_deliveries']} + rejected {rejected_deliveries}",
        f"billing:            input {counts['billing']} = fact_billing {loaded['fact_billing']} + rejected {rejected_billing}",
        f"dim_date rows:      {loaded['dim_date']}",
        f"dim_org rows:       {loaded['dim_org']}",
        f"dq checks fired:    {len(dq)} (see output/dq_report.csv)",
        "",
        "RECONCILIATION: " + ("OK - every input row is loaded or explicitly rejected" if recon_ok else "FAILED"),
    ]
    with open(os.path.join(OUT, "reconciliation_summary.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    con.close()
    return 0 if recon_ok else 1


if __name__ == "__main__":
    sys.exit(main())
