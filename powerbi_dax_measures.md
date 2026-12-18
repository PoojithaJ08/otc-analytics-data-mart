# Power BI DAX measures — OTC Analytics Data Mart

Measure definitions for a Power BI model built on the CSV extracts in
`output/` (the fact and dimension exports from this project). This is a
measures document only — no dashboard is published or claimed; the measures
below mirror the SQL KPIs in `analytics_queries.sql` so the same numbers
can be reproduced in either tool.

## Model relationships

- `fact_sales_orders[customer_id]` → `dim_customer[customer_id]` (many-to-one)
- `fact_sales_orders[material_id]` → `dim_material[material_id]`
- `fact_deliveries[order_id + item_no]` and `fact_billing[delivery_id]` link
  the delivery and billing facts back to the order item they fulfil
- Each fact's date columns → `dim_date[date_key]` (use `order_date` as the
  active relationship on `fact_sales_orders`; delivery/billing dates as
  inactive relationships, activated with `USERELATIONSHIP` where needed)
- `dim_org` filters all three facts on `sales_org` + `plant`

## Measures

```dax
Total Net Sales =
SUM ( fact_billing[net_value_usd] )

Ordered Qty (excl. cancelled) =
CALCULATE ( SUM ( fact_sales_orders[ordered_qty] ), fact_sales_orders[is_cancelled] = 0 )

Delivered Qty =
SUM ( fact_deliveries[delivered_qty] )

Fill Rate % =
DIVIDE ( [Delivered Qty], [Ordered Qty (excl. cancelled)] )

On-Time Delivery % =
DIVIDE (
    CALCULATE ( COUNTROWS ( fact_deliveries ),
                fact_deliveries[delivery_date] <= fact_deliveries[requested_delivery_date] ),
    COUNTROWS ( fact_deliveries )
)

Billed Qty =
SUM ( fact_billing[billed_qty] )

Billing Accuracy % =
-- billed qty as a share of delivered qty, on delivery lines that have been billed
-- (fact_billing carries delivered_qty alongside billed_qty for exactly this check)
DIVIDE ( [Billed Qty], SUM ( fact_billing[delivered_qty] ) )

Avg Cycle Days =
AVERAGE ( fact_deliveries[cycle_days] )

Open Order Value =
-- order items (excl. cancelled) with no matching row in fact_billing;
-- in the model this is a calculated flag on fact_sales_orders (is_billed)
-- set by a NOT IN check on order_id + item_no during the build
CALCULATE (
    SUM ( fact_sales_orders[net_value_usd] ),
    fact_sales_orders[is_cancelled] = 0,
    fact_sales_orders[is_billed] = 0
)
```

Notes:
- Fill Rate % and On-Time Delivery % use exactly the definitions in
  `analytics_queries.sql` Q1/Q2 (cancelled orders excluded; on-time counted
  per delivery line against the requested delivery date).
- Billing Accuracy % follows Q3: it is measured only over delivery lines
  that have a billing document, so delivered-but-not-billed items show up
  in Open Order Value instead of dragging the accuracy rate down.
