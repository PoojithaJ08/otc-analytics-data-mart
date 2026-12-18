#!/usr/bin/env python3
"""Run the KPI queries from analytics_queries.sql against otc_mart.db.

Writes output/kpi_results.md with the real numbers, a KPI summary CSV, and
Power BI-ready CSV extracts of the fact and dimension tables under output/.
Standard library only. Run etl_build_mart.py first.
"""
import csv
import os
import re
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "output")
DB = os.path.join(BASE, "otc_mart.db")
SQL_FILE = os.path.join(BASE, "analytics_queries.sql")

EXPORT_TABLES = ["dim_customer", "dim_material", "dim_date", "dim_org",
                 "fact_sales_orders", "fact_deliveries", "fact_billing"]


def load_queries():
    text = open(SQL_FILE, encoding="utf-8").read()
    parts = re.split(r"-- Q(\d+): ([^\n]+)\n", text)
    # parts: [prelude, num, title, body, num, title, body, ...]
    queries = []
    for i in range(1, len(parts), 3):
        body = parts[i + 2].strip()
        # strip leading comment lines inside the body
        body = "\n".join(l for l in body.splitlines() if not l.strip().startswith("--")).strip()
        queries.append((int(parts[i]), parts[i + 1].strip(), body))
    return queries


def fmt(v):
    if isinstance(v, float):
        return f"{v:,.2f}"
    return str(v)


def main():
    if not os.path.exists(DB):
        print("otc_mart.db not found - run: python3 etl_build_mart.py", file=sys.stderr)
        return 1
    os.makedirs(OUT, exist_ok=True)
    con = sqlite3.connect(DB)
    cur = con.cursor()

    sections = []
    summary_rows = []
    for num, title, sql in load_queries():
        rows = cur.execute(sql).fetchall()
        cols = [d[0] for d in cur.description]
        sections.append((num, title, cols, rows))
        if num in (1, 2, 3, 4) and rows:
            summary_rows.append([f"Q{num}", title.split(" - ")[0], cols[0], rows[0][0]])

    with open(os.path.join(OUT, "kpi_results.md"), "w", encoding="utf-8") as f:
        f.write("# OTC Analytics Data Mart - KPI results\n\n")
        f.write("Real output from `python3 run_kpis.py` against the mart built from the "
                "SYNTHETIC/SAMPLE extracts in `sample_input/`. These numbers describe the "
                "sample data only - they are not client results.\n\n")
        for num, title, cols, rows in sections:
            f.write(f"## Q{num}: {title}\n\n")
            f.write("| " + " | ".join(cols) + " |\n")
            f.write("|" + "---|" * len(cols) + "\n")
            for r in rows:
                f.write("| " + " | ".join(fmt(v) for v in r) + " |\n")
            f.write("\n")

    with open(os.path.join(OUT, "kpi_summary.csv"), "w", newline="", encoding="utf-8") as fcsv:
        w = csv.writer(fcsv)
        w.writerow(["query", "kpi", "metric", "value"])
        w.writerows(summary_rows)

    for t in EXPORT_TABLES:
        rows = cur.execute(f"SELECT * FROM {t}").fetchall()
        cols = [d[0] for d in cur.description]
        with open(os.path.join(OUT, f"{t}.csv"), "w", newline="", encoding="utf-8") as fcsv:
            w = csv.writer(fcsv)
            w.writerow(cols)
            w.writerows(rows)

    con.close()
    print("Wrote output/kpi_results.md, output/kpi_summary.csv and "
          f"{len(EXPORT_TABLES)} Power BI-ready table CSVs to output/")
    for num, title, cols, rows in sections[:4]:
        print(f"Q{num} {cols[0]} = {rows[0][0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
