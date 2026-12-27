"""Reproducible analysis for India's AI Open, Zippto Night Owl, v1.1."""
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
import json
import urllib.request
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path(__file__).resolve().parent
ARCHIVE = BASE / "data" / "zippto_night_owl_v1.1.zip"
URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
START = pd.Timestamp("2026-08-03")
LAUNCH = pd.Timestamp("2026-09-28")
END = pd.Timestamp("2026-11-23") # exclusive, 16 full weeks
CITIES = {"bengaluru":"Bengaluru", "bangalore":"Bengaluru","blr":"Bengaluru",
          "mumbai":"Mumbai","bombay":"Mumbai","gurugram":"Gurugram","gurgaon":"Gurugram",
          "hyderabad":"Hyderabad","hyd":"Hyderabad"}

def read_source():
    if ARCHIVE.exists():
        z = ZipFile(ARCHIVE)
    else:
        with urllib.request.urlopen(URL, timeout=90) as response:
            z = ZipFile(BytesIO(response.read()))
    with z:
        tables={name: pd.read_csv(z.open(name+".csv")) for name in
                ["orders","customers","stores","riders","experiment_assignment","cost_rider_by_hour"]}
        cost=json.loads(z.read("cost_sheet.json"))
    return tables,cost

def load_data():
    t,cost=read_source()
    raw=t["orders"].copy()
    utc=raw.created_at.str.endswith("Z")
    assert utc.eq(raw.source_system.eq("legacy_pos")).all(), "UTC system mismatch"
    o=raw.copy()
    o["city"]=o.city.str.strip().str.lower().map(CITIES)
    assert o.city.notna().all()
    o["timestamp"]=pd.to_datetime(o.created_at.str.rstrip("Z"),format="mixed")+pd.to_timedelta(utc.astype(int)*330,unit="m")
    canonical=o.drop(columns=["created_at","source_system"]).copy()
    assert canonical.drop_duplicates().order_id.is_unique, "Conflicting duplicate IDs"
    u=o.drop_duplicates("order_id").copy()
    production=u.loc[~u.is_test].copy()
    d=production.loc[production.status.eq("DELIVERED")].copy()
    r=production.loc[production.status.eq("REFUNDED")].copy()
    r["original_order_id"]=r.order_id.str.replace(r"-R$","",regex=True)
    assert r.gmv.lt(0).all() and r.original_order_id.isin(d.order_id).all()
    refunds=r.groupby("original_order_id").gmv.sum().mul(-1)
    d["refund"]=d.order_id.map(refunds).fillna(0)
    d["net_gmv"]=d.gmv-d.refund
    assert d.refund.le(d.gmv).all()
    d["date"]=d.timestamp.dt.normalize()
    d["hour"]=d.timestamp.dt.hour
    d["band"]=np.where(d.hour.lt(4),"Night","Day")
    d["hour_band"]=pd.cut(d.hour,[-1,3,5,21,23],labels=["00–04 Night","04–06 Early","06–22 Day","22–24 Late"]).astype(str)
    d["week"]=((d.date-START).dt.days//7+1).astype(int)
    d["on_time"]=d.delivered_minutes.le(d.promised_minutes)
    # The cost sheet's primary definition does NOT deduct refunds from GMV in revenue.
    # Report refund-adjusted sensitivity separately; do not double-count refunds.
    d["net_revenue"]=cost["gross_margin_on_goods"]*(d.gmv-d.discount)+d.delivery_fee
    d["rider_cost"]=d.hour.map(t["cost_rider_by_hour"].set_index("hour").rider_cost_per_order)
    d["packaging_cost"]=float(cost["packaging_cost_per_order"])
    d["variable_cm"]=d.net_revenue-d.rider_cost-d.packaging_cost
    d["refund_adjusted_variable_cm"]=d.variable_cm-cost["gross_margin_on_goods"]*d.refund
    assert d.timestamp.ge(START).all() and d.timestamp.lt(END).all()
    assert d.delivered_minutes.notna().all() and d.rider_cost.notna().all()
    assert d.order_id.is_unique and d.gmv.gt(0).all()
    stores=t["stores"]
    assert d.city.eq(d.store_id.map(stores.set_index("store_id").city)).all()
    assert d.customer_id.isin(t["customers"].customer_id).all()
    assert d.rider_id.isin(t["riders"].rider_id).all()
    a=t["experiment_assignment"]
    assert a.customer_id.is_unique and a.customer_id.isin(t["customers"].customer_id).all()
    d=d.merge(a[["customer_id","experiment_group"]],on="customer_id",how="left",validate="many_to_one")
    assert d.experiment_group.notna().all()
    # Full night roster: independent of delivered orders, including zero-order store-nights.
    enabled=stores.loc[stores.night_enabled,["store_id","city"]]
    roster=enabled.merge(pd.DataFrame({"date":pd.date_range(LAUNCH,END-pd.Timedelta(days=1))}),how="cross")
    roster["week"]=((roster.date-START).dt.days//7+1).astype(int)
    roster["fixed_cost"]=float(cost["night_store_cost_per_store_per_night_inr"])
    nights=d.loc[d.date.ge(LAUNCH)&d.band.eq("Night")]
    assert nights.store_id.isin(enabled.store_id).all()
    count=nights.groupby(["store_id","date"]).size().rename("night_orders")
    roster=roster.merge(count,on=["store_id","date"],how="left",validate="one_to_one")
    roster["night_orders"]=roster.night_orders.fillna(0).astype(int)
    roster["cost_per_order"]=roster.fixed_cost.div(roster.night_orders.replace(0,np.nan))
    alloc=roster.set_index(["store_id","date"]).cost_per_order
    d["store_cost"]=0.0
    d.loc[nights.index,"store_cost"]=pd.MultiIndex.from_frame(d.loc[nights.index,["store_id","date"]]).map(alloc)
    assert d.store_cost.notna().all()
    d["cm"]=d.variable_cm-d.store_cost
    d["refund_adjusted_cm"]=d.refund_adjusted_variable_cm-d.store_cost
    idle=roster.loc[roster.night_orders.eq(0)].copy()
    assert np.isclose(d.store_cost.sum()+idle.fixed_cost.sum(),roster.fixed_cost.sum())
    assert len(raw)==len(d)+len(r)+production.status.eq("CANCELLED").sum()+u.is_test.sum()+raw.duplicated("order_id").sum()
    quality={
      "raw_rows":len(raw),"duplicate_rows":int(raw.duplicated("order_id").sum()),
      "exact_raw_duplicates":int(raw.duplicated().sum()),
      "unique_rows":len(u),"raw_utc_rows":int(utc.sum()),
      "unique_utc_rows":int(u.source_system.eq("legacy_pos").sum()),
      "raw_city_alias_rows":int(raw.city.ne(o.city).sum()),
      "unique_city_alias_rows":int(raw.loc[u.index,"city"].ne(u.city).sum()),
      "raw_test_rows":int(raw.is_test.sum()),"unique_test_rows":int(u.is_test.sum()),
      "production_rows":len(production),"refund_rows":len(r),"cancelled_rows":int(production.status.eq("CANCELLED").sum()),
      "delivered_rows":len(d),"unmatched_refund_rows":int((~r.original_order_id.isin(d.order_id)).sum()),
      "enabled_stores":len(enabled),"store_nights":len(roster),"zero_order_store_nights":len(idle),
      "total_night_fixed_cost":float(roster.fixed_cost.sum()),
      "raw_null_promo":int(raw.promo_code.isna().sum()),"raw_null_delivered_minutes":int(raw.delivered_minutes.isna().sum()),
      "delivered_null_minutes":int(d.delivered_minutes.isna().sum())}
    return d,roster,a,t["customers"],quality,cost

def repeat_rate(df):
    n=df.groupby("customer_id").size()
    return float(n.ge(2).mean()*100) if len(n) else np.nan

def summarize(df, idle_cost=0):
    n=len(df)
    if not n:
        return dict(orders=0,gmv=0,net_gmv=0,aov=np.nan,on_time_pct=np.nan,repeat_pct=np.nan,refund_pct=np.nan,
                    net_revenue=0,rider_cost=0,packaging_cost=0,store_cost=float(idle_cost),cm_total=-float(idle_cost),cm_per_order=np.nan,
                    refund_adjusted_cm_per_order=np.nan)
    return dict(orders=n,gmv=df.gmv.sum(),net_gmv=df.net_gmv.sum(),aov=df.gmv.mean(),on_time_pct=df.on_time.mean()*100,
                repeat_pct=repeat_rate(df),refund_pct=df.refund.sum()/df.gmv.sum()*100,
                net_revenue=df.net_revenue.sum(),rider_cost=df.rider_cost.sum(),packaging_cost=df.packaging_cost.sum(),
                store_cost=df.store_cost.sum()+idle_cost,cm_total=df.cm.sum()-idle_cost,cm_per_order=(df.cm.sum()-idle_cost)/n,
                refund_adjusted_cm_per_order=(df.refund_adjusted_cm.sum()-idle_cost)/n)

def diff_test(t,c):
    """Welch difference of user-level outcomes, 95% CI, two-sided p."""
    t,c=np.asarray(t,float),np.asarray(c,float)
    diff=t.mean()-c.mean()
    vt=t.var(ddof=1)/len(t); vc=c.var(ddof=1)/len(c)
    se=np.sqrt(vt+vc)
    dof=(vt+vc)**2/(vt**2/(len(t)-1)+vc**2/(len(c)-1)) if se else np.inf
    crit=stats.t.ppf(.975,dof)
    return diff,diff-crit*se,diff+crit*se,float(2*stats.t.sf(abs(diff/se),dof)) if se else (1.0 if diff==0 else 0.0)

def ratio_test(t,c,numerator,denominator="night_orders"):
    """User-cluster delta method for difference in ratios of totals."""
    def calc(x):
        y=x[numerator].to_numpy(); n=x[denominator].to_numpy()
        ratio=y.sum()/n.sum()
        influence=(y-ratio*n)/n.mean()
        return ratio,influence
    rt,it=calc(t); rc,ic=calc(c)
    # Influence values are centered: test the observed ratio difference, not their means.
    _,lo,hi,_=diff_test(it,ic)
    vt=it.var(ddof=1)/len(it); vc=ic.var(ddof=1)/len(ic)
    se=np.sqrt(vt+vc)
    dof=(vt+vc)**2/(vt**2/(len(it)-1)+vc**2/(len(ic)-1)) if se else np.inf
    p=float(2*stats.t.sf(abs((rt-rc)/se),dof)) if se else (1.0 if rt==rc else 0.0)
    return rt,rc,rt-rc,rt-rc+lo,rt-rc+hi,p

def user_panel(d,a,customers):
    n=d.loc[d.date.ge(LAUNCH)&d.band.eq("Night")]
    g=n.groupby("customer_id").agg(night_orders=("order_id","size"),night_gmv=("gmv","sum"),night_cm=("cm","sum"),
                                     variable_cm=("variable_cm","sum"))
    p=a.merge(customers[["customer_id","city"]],on="customer_id",validate="one_to_one").merge(g,on="customer_id",how="left",validate="one_to_one")
    cols=list(g.columns);p[cols]=p[cols].fillna(0)
    p["converted"]=p.night_orders.gt(0).astype(int)
    return p

def experiment(d,a,customers):
    panel=user_panel(d,a,customers)
    t=panel.loc[panel.experiment_group.eq("free_delivery")]; c=panel.loc[panel.experiment_group.eq("control")]
    rows=[]
    for title,col,mult in [("Night conversion (%)","converted",100),("Night orders / assigned user","night_orders",1),
                           ("Night variable CM / assigned user (INR)","variable_cm",1),
                           ("Night allocated CM / assigned user (INR)","night_cm",1)]:
        diff,lo,hi,p=diff_test(t[col]*mult,c[col]*mult)
        rows.append([title,t[col].mean()*mult,c[col].mean()*mult,diff,lo,hi,p])
    for title,col in [("Night AOV (INR)","night_gmv"),("Night allocated CM / order (INR)","night_cm")]:
        rt,rc,diff,lo,hi,p=ratio_test(t,c,col)
        rows.append([title,rt,rc,diff,lo,hi,p])
    results=pd.DataFrame(rows,columns=["metric","free_delivery","control","difference","ci_low","ci_high","p_value"])
    obs=[len(t),len(c)]
    srm=stats.chisquare(obs)
    balance=pd.crosstab(panel.city,panel.experiment_group)
    city_chi=stats.chi2_contingency(balance)
    pre=d.loc[d.date.lt(LAUNCH)].groupby("customer_id").size()
    panel["pre_orders"]=panel.customer_id.map(pre).fillna(0)
    t1=panel[panel.experiment_group.eq("free_delivery")].pre_orders
    c1=panel[panel.experiment_group.eq("control")].pre_orders
    pre_diff=diff_test(t1,c1)
    balance_info={"free_delivery_users":len(t),"control_users":len(c),"srm_p":float(srm.pvalue),
                  "city_balance_p":float(city_chi.pvalue),"pre_orders_free":float(t1.mean()),"pre_orders_control":float(c1.mean()),
                  "pre_orders_p":pre_diff[3],"pre_orders_smd":float((t1.mean()-c1.mean())/np.sqrt((t1.var()+c1.var())/2))}
    novelty=[]
    for week in range(9,17):
        w=d.loc[d.week.eq(week)&d.band.eq("Night")].groupby("customer_id").size()
        x=t.customer_id.map(w).fillna(0); y=c.customer_id.map(w).fillna(0)
        diff,lo,hi,p=diff_test(x,y)
        novelty.append([week,x.mean(),y.mean(),(x.mean()/y.mean()-1)*100,diff,lo,hi,p])
    novelty=pd.DataFrame(novelty,columns=["week","free_delivery","control","lift_pct","difference","ci_low","ci_high","p_value"])
    # Pre-specified descriptive early vs late contrast, paired within user.
    early=d.loc[d.week.between(9,12)&d.band.eq("Night")].groupby("customer_id").size()
    late=d.loc[d.week.between(13,16)&d.band.eq("Night")].groupby("customer_id").size()
    delta=lambda x:x.customer_id.map(late).fillna(0)-x.customer_id.map(early).fillna(0)
    novelty_change=diff_test(delta(t),delta(c))
    balance_info["late_minus_early_diff"]=novelty_change[0]
    balance_info["late_minus_early_ci_low"]=novelty_change[1]
    balance_info["late_minus_early_ci_high"]=novelty_change[2]
    balance_info["late_minus_early_p"]=novelty_change[3]
    return panel,results,novelty,balance,balance_info

def answer_questions(d,roster,a,quality):
    p=d.loc[d.date.ge(LAUNCH)]; n=p.loc[p.band.eq("Night")]; day=p.loc[p.band.eq("Day")]
    idle=roster.loc[roster.night_orders.eq(0)]
    city_net=p.groupby("city").net_gmv.sum().sort_values(ascending=False)
    bands=pd.DataFrame({b:summarize(x,idle.fixed_cost.sum() if b=="Night" else 0) for b,x in p.groupby("band")}).T
    city_night=pd.DataFrame({city:summarize(n.loc[n.city.eq(city)],idle.loc[idle.city.eq(city),"fixed_cost"].sum()) for city in sorted(p.city.unique())}).T.sort_values("cm_per_order")
    exp=a.groupby("experiment_group").size().rename("assigned_users").to_frame().join(n.groupby("experiment_group").size().rename("night_orders")).fillna(0)
    exp["orders_per_user"]=exp.night_orders/exp.assigned_users
    lift=(exp.loc["free_delivery","orders_per_user"]/exp.loc["control","orders_per_user"]-1)*100
    answers={
      "1":len(d),"2":city_net.to_dict(),"3":len(n)/len(p)*100,
      "4":bands.aov.to_dict(),"5":bands.on_time_pct.to_dict(),"6":bands.cm_per_order.to_dict(),
      "7":{"city":city_night.index[0],"cm_per_order":city_night.iloc[0].cm_per_order},
      "8":repeat_rate(n),"9":bands.refund_pct.to_dict(),"10":quality["duplicate_rows"],
      "11":quality["raw_utc_rows"],"12":{"orders_per_user":exp.orders_per_user.to_dict(),"lift_pct":lift}}
    return answers,bands,city_night,exp

def run():
    d,roster,a,customers,quality,cost=load_data()
    answers,bands,city_night,exp=answer_questions(d,roster,a,quality)
    panel,experiment_results,novelty,balance,balance_info=experiment(d,a,customers)
    p=d.loc[d.date.ge(LAUNCH)];n=p.loc[p.band.eq("Night")]
    idle=roster.loc[roster.night_orders.eq(0)]
    city_band=pd.DataFrame([dict(city=city,band=band,**summarize(x,idle.loc[idle.city.eq(city),"fixed_cost"].sum() if band=="Night" else 0)) for (city,band),x in p.groupby(["city","band"])])
    hourly=pd.DataFrame([dict(city=city,hour_band=band,**summarize(x,idle.loc[idle.city.eq(city),"fixed_cost"].sum() if band=="00–04 Night" else 0)) for (city,band),x in p.groupby(["city","hour_band"])])
    # Bonus: association only; compare day orders of post-launch night adopters and other assigned users.
    day_counts=p.loc[p.band.eq("Day")].groupby("customer_id").size()
    panel["day_orders"]=panel.customer_id.map(day_counts).fillna(0)
    bonus=panel.groupby("converted").agg(users=("customer_id","size"),mean_day_orders=("day_orders","mean"))
    # Conservative baseline forecast: average last four observed weeks, with empirical variation.
    weekly=n.groupby("week").size()
    recent=weekly.tail(4)
    forecast=pd.DataFrame({"week":range(17,21),"forecast_orders":recent.mean(),"low_scenario":recent.min(),"high_scenario":recent.max()})
    dest=BASE/"results";dest.mkdir(exist_ok=True)
    for name,frame in [("day_night",bands),("city_night",city_night),("city_band",city_band),("hour_band",hourly),
                       ("experiment_counts",exp),("experiment_tests",experiment_results),("novelty",novelty),("city_balance",balance),
                       ("bonus_day_orders",bonus),("forecast",forecast),("store_night_ledger",roster)]:
        frame.to_csv(dest/(name+".csv"),index=name not in ["city_band","hour_band","experiment_tests","novelty","forecast","store_night_ledger"])
    (dest/"summary.json").write_text(json.dumps({"quality":quality,"answers":answers,"balance":balance_info,
        "since_launch_orders":len(p),"night_orders":len(n),"day_orders":len(p)-len(n)},indent=2,default=lambda x:x.item()))
    print(json.dumps(answers,indent=2,default=lambda x:x.item()));print(experiment_results.to_string(index=False));print(balance_info)
    return d,roster,a,customers,quality,cost

if __name__=="__main__":
    run()
