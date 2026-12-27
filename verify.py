"""Independent SQLite cross-check of core outputs and CI consistency."""
import json, sqlite3
import numpy as np
import pandas as pd
from analysis import BASE, load_data, read_source, LAUNCH

d,roster,a,customers,q,cost=load_data()
s=json.loads((BASE/"results"/"summary.json").read_text())["answers"]
con=sqlite3.connect(":memory:")
p=d.loc[d.date.ge(LAUNCH),["order_id","customer_id","city","band","gmv","refund","delivery_fee","discount","on_time","rider_cost","packaging_cost","store_cost","experiment_group"]].copy()
p.to_sql("post",con,index=False)
a.to_sql("assignments",con,index=False)
sql=lambda query:pd.read_sql_query(query,con)
assert len(d)==s["1"]
for _,r in sql("SELECT city,SUM(gmv-refund) AS net_gmv FROM post GROUP BY city").iterrows():
    assert np.isclose(r.net_gmv,s["2"][r.city],rtol=1e-10)
assert np.isclose(sql("SELECT 100.0 * SUM(band='Night') / COUNT(*) AS share FROM post").share.iloc[0],s["3"])
for _,r in sql("SELECT band,AVG(gmv) aov,100.0*AVG(on_time) ontime,100.0*SUM(refund)/SUM(gmv) refund_rate,AVG(0.22*(gmv-discount)+delivery_fee-rider_cost-packaging_cost-store_cost) cm FROM post GROUP BY band").iterrows():
    assert np.isclose(r.aov,s["4"][r.band])
    assert np.isclose(r.ontime,s["5"][r.band])
    assert np.isclose(r.cm,s["6"][r.band]) # roster has no idle cost for official data
    assert np.isclose(r.refund_rate,s["9"][r.band])
worst=sql("SELECT city, AVG(0.22*(gmv-discount)+delivery_fee-rider_cost-packaging_cost-store_cost) cm FROM post WHERE band='Night' GROUP BY city ORDER BY cm LIMIT 1").iloc[0]
assert worst.city==s["7"]["city"] and np.isclose(worst.cm,s["7"]["cm_per_order"])
repeat=sql("WITH n AS (SELECT customer_id,COUNT(*) AS cnt FROM post WHERE band='Night' GROUP BY customer_id) SELECT 100.0 * AVG(cnt>=2) AS repeat FROM n").repeat.iloc[0]
assert np.isclose(repeat,s["8"])
raw=read_source()[0]["orders"]
assert len(raw)-raw.order_id.nunique()==s["10"]
assert raw.created_at.str.endswith("Z").sum()==s["11"]
rates=sql("SELECT a.experiment_group, COUNT(p.order_id)*1.0 / COUNT(DISTINCT a.customer_id) AS rate FROM assignments a LEFT JOIN post p ON a.customer_id=p.customer_id AND p.band='Night' GROUP BY a.experiment_group").set_index("experiment_group").rate
for k,v in rates.items():
    assert np.isclose(v,s["12"]["orders_per_user"][k])
assert np.isclose(100*(rates["free_delivery"]/rates["control"]-1),s["12"]["lift_pct"])
assert np.isclose(roster.fixed_cost.sum(),d.store_cost.sum()+roster.loc[roster.night_orders.eq(0),"fixed_cost"].sum())
t=pd.read_csv(BASE/"results"/"experiment_tests.csv")
assert ((t.p_value<0.05)==((t.ci_low>0)|(t.ci_high<0))).all()
print("PASS: all 12 answers, fixed cost reconciliation, CI/p-value agreement")
