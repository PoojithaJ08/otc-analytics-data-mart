# OTC Analytics Data Mart

**Poojitha Krishna Jonnalagadda** — Senior SAP Functional Consultant & Data Engineer · 9 years · SAP SD/MM/PP + S/4HANA (OTC/P2P) · Virginia Beach, VA
pkj08.work@gmail.com · [linkedin.com/in/poojithaj11](https://linkedin.com/in/poojithaj11) · H4 EAD, no sponsorship required

## Why I built this

On OTC programmes, the questions I get asked are always the same few: what's our fill rate, are we delivering on time, does billing match what actually shipped. Answering them out of raw SAP extracts is painful — the data's spread across orders, deliveries and billing, and some of it is just wrong. So this is the version I build for reporting: sample SAP-style Order-to-Cash extracts go in one end, a star-schema warehouse with those KPIs comes out the other. It's built and queried the way I build reporting data on migration and OTC programmes (programme background: 25,000 master-data records across 35 data objects and 8 plants, 250 integration test scenarios, at Infogain).

> **Sample-data disclaimer:** every row in `sample_input/` is
> SYNTHETIC/SAMPLE data, generated for this demonstration. Customer and
> material names are invented, and every number in `output/` describes
> the sample data only — not any client, employer or real order.

## Architecture

```
sample_input/ (6 CSV extracts: customers, materials, sales order headers + items, deliveries, billing)
      │
      ▼  etl_build_mart.py  (Python, standard library only)
staging tables (1:1 with the extracts)
      │
      ▼  data-quality checks ──► output/dq_report.csv (rejects are reported, never silent)
star schema in SQLite (otc_mart.db)
  dims:  dim_customer · dim_material · dim_date · dim_org
  facts: fact_sales_orders (item grain) · fact_deliveries · fact_billing
      │
      ├──► analytics_queries.sql ──► run_kpis.py ──► output/kpi_results.md + output/kpi_summary.csv
      └──► Power BI-ready extracts: output/dim_*.csv + output/fact_*.csv
           (measures: powerbi_dax_measures.md)
```

The design detail — grains, keys, relationships, and choices like how
cancelled orders and late deliveries are handled — is in
[data_model.md](data_model.md).

## How to run (one build + one KPI command)

```bash
python3 etl_build_mart.py   # builds otc_mart.db, writes reconciliation + DQ report
python3 run_kpis.py         # writes KPI results and the Power BI-ready CSVs
```

No installs, no database server — Python 3 standard library (`csv`,
`sqlite3`) only. `otc_mart.db` is a small (~60 KB) sample mart, and I've
included it so the SQL can be explored without rebuilding; running the ETL
regenerates it from scratch anyway.

## KPIs (definitions in analytics_queries.sql)

| KPI | Definition | Sample result |
|---|---|---|
| Order fill rate | delivered qty ÷ ordered qty, cancelled orders excluded | **95.57%** (582 of 609) |
| On-time delivery % | delivery lines on/before the requested delivery date | **93.48%** (43 of 46 lines) |
| Billing accuracy % | billed qty ÷ delivered qty on billed lines | **99.64%** (1 mismatched line) |
| Avg order cycle time | order date → delivery date | **6.26 days** |
| Net sales by sales org / plant | billed net value, grouped | top: sales org 2000 — $9,137.55 |
| Top customers by net sales | billed net value per customer | top: C1010 — $3,925.00 |
| Open orders not yet billed | order items with no billing document | 3 orders, $2,794.86 open |

I put the usual defects in the sample data on purpose — a cancelled order,
orders with no delivery, late deliveries, a partial delivery, a billing
quantity mismatch, a negative-quantity item, an orphan delivery reference.
Real OTC data has all of these, and the DQ checks and KPIs need something
real to catch. Reconciliation from the actual run: 51 order items = 50 loaded +
1 rejected; 47 deliveries = 46 loaded + 1 rejected; 44 billing rows = 44
loaded + 0 rejected — **RECONCILIATION: OK** (see
`output/reconciliation_summary.txt`).

## Skills demonstrated

| Skill | Where |
|---|---|
| Data modelling (star schema) | `data_model.md`, dims/facts in `etl_build_mart.py` |
| ETL/ELT with Python + SQL | `etl_build_mart.py` (staging → DQ → facts, SQLite) |
| Data quality & reconciliation | `output/dq_report.csv`, `output/reconciliation_summary.txt` |
| SQL analytics / KPI design | `analytics_queries.sql` (7 commented queries), `output/kpi_results.md` |
| SAP OTC domain (SD) | extract design, KPI definitions, cancelled/late/partial handling |
| BI-ready outputs | Power BI-ready fact/dim CSVs in `output/`, DAX measures in `powerbi_dax_measures.md` |
| Snowflake / dbt / AWS / Azure | notes level — the same staging → mart pattern is what I implement on those platforms; see the cloud pipeline project in this showcase for the PySpark/Snowflake/dbt artifacts |

## Files

| File | What it is |
|---|---|
| `sample_input/` | 6 SYNTHETIC/SAMPLE extract CSVs (12 customers, 10 materials, 40 orders, 51 items, 47 deliveries, 44 billing rows) |
| `etl_build_mart.py` | ETL: staging, dimensions, facts, DQ checks, reconciliation |
| `analytics_queries.sql` | 7 commented KPI queries, runnable against `otc_mart.db` |
| `run_kpis.py` | Executes the queries; writes KPI results + BI-ready CSVs |
| `data_model.md` | Star schema: grains, keys, relationships, design choices |
| `powerbi_dax_measures.md` | DAX measures matching the KPIs (measures doc only — no dashboard claimed) |
| `output/` | Real run outputs: `kpi_results.md`, `kpi_summary.csv`, `reconciliation_summary.txt`, `dq_report.csv`, fact/dim CSVs |
