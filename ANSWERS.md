# The 12 business questions

All queries use cleaned delivered orders and the original-order refund join. Launch = 28 Sep 2026. Run the setup in the notebook once before executing queries. INR where applicable.

| Q | Metric | Answer | Executable Python query |
|---|---|---|---|
| 1 | Clean delivered orders, all 16 weeks | 316,981 | `len(d)` |
| 2 | Ranked net GMV by city since launch | Bengaluru: 32,123,771.7400; Mumbai: 29,164,027.4900; Gurugram: 17,017,372.6600; Hyderabad: 16,815,852.5200 | `p.groupby("city").net_gmv.sum().sort_values(ascending=False)` |
| 3 | Night share of orders (%) | 16.8904 | `100 * len(n) / len(p)` |
| 4 | Night and day AOV (INR) | Day: 575.3008; Night: 475.0760 | `p.groupby("band").gmv.mean()` |
| 5 | Night and day on-time (%) | Day: 66.5840; Night: 80.3122 | `100 * p.groupby("band").on_time.mean()` |
| 6 | Night and day CM per order (INR) | Day: 97.1743; Night: -21.5218 | `pd.Series({b: summarize(g, idle.fixed_cost.sum() if b == "Night" else 0)["cm_per_order"] for b,g in p.groupby("band")})` |
| 7 | Worst city for night CM per order | Hyderabad: -52.1431 | `pd.Series({city: summarize(g, idle.loc[idle.city.eq(city),"fixed_cost"].sum())["cm_per_order"] for city,g in n.groupby("city")}).sort_values().head(1)` |
| 8 | Night repeat customers (%) | 85.7159 | `repeat_rate(n)` |
| 9 | Night and day refunded GMV (%) | Day: 1.8104; Night: 2.7188 | `100 * p.groupby("band").refund.sum() / p.groupby("band").gmv.sum()` |
| 10 | Duplicate order rows removed | 3,702 | `int(raw.duplicated("order_id").sum())` |
| 11 | Raw rows stamped UTC | 102,224 | `int(raw.created_at.str.endswith("Z").sum())` |
| 12 | Night orders per assigned user and lift (%) | control: 0.6501; free_delivery: 0.7467; lift: 14.8550% | `(rates := n.groupby("experiment_group").size() / a.groupby("experiment_group").size(), (rates["free_delivery"] / rates["control"] - 1) * 100)` |
