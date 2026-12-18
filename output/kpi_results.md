# OTC Analytics Data Mart - KPI results

Real output from `python3 run_kpis.py` against the mart built from the SYNTHETIC/SAMPLE extracts in `sample_input/`. These numbers describe the sample data only - they are not client results.

## Q1: Order fill rate - delivered qty / ordered qty, non-cancelled orders

| fill_rate_pct | delivered_qty | ordered_qty |
|---|---|---|
| 95.57 | 582 | 609 |

## Q2: On-time delivery rate - delivery lines on or before the requested delivery date

| on_time_pct | on_time_lines | delivery_lines |
|---|---|---|
| 93.48 | 43 | 46 |

## Q3: Billing accuracy - billed qty vs delivered qty on billed delivery lines

| billing_accuracy_pct | billed_qty | delivered_qty_on_billed_lines | mismatched_lines |
|---|---|---|---|
| 99.64 | 555 | 557 | 1 |

## Q4: Average order cycle time - order date to delivery date, in days

| avg_cycle_days | min_cycle_days | max_cycle_days |
|---|---|---|
| 6.26 | 6 | 10 |

## Q5: Net sales (billed) by sales org and plant

| sales_org | plant | billing_lines | billed_qty | net_sales_usd |
|---|---|---|---|---|
| 2000 | 2000 | 12 | 202 | 9,137.55 |
| 3000 | 3000 | 9 | 135 | 3,903.55 |
| 1000 | 1000 | 10 | 107 | 3,898.11 |
| 4000 | 4000 | 13 | 111 | 3,023.59 |

## Q6: Top 5 customers by net sales (billed)

| customer_id | customer_name | net_sales_usd | billed_orders |
|---|---|---|---|
| C1010 | Sample Retailer Juliett | 3,925.00 | 3 |
| C1004 | Sample Retailer Delta | 3,777.55 | 3 |
| C1011 | Sample Distributor Kilo | 1,950.00 | 3 |
| C1002 | Sample Distributor Bravo | 1,548.25 | 3 |
| C1008 | Sample Distributor Hotel | 1,460.00 | 2 |

## Q7: Open orders not yet billed - ordered value with no billing document

| order_id | customer_id | order_status | open_items | open_order_value_usd |
|---|---|---|---|---|
| 5020 | C1008 | COMPLETED | 2 | 2,160.00 |
| 5038 | C1002 | OPEN | 1 | 495.00 |
| 5039 | C1003 | OPEN | 1 | 139.86 |

