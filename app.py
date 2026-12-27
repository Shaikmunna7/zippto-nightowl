import json
import pandas as pd
import numpy as np
import streamlit as st
import altair as alt
from analysis import BASE, LAUNCH, load_data, summarize, repeat_rate

st.set_page_config(page_title="Zippto | Night Owl",page_icon="🌙",layout="wide")
st.markdown("""
<style>
.block-container{padding-top:1.7rem; padding-bottom:2rem}
[data-testid="stMetric"]{background:#17263e;border:1px solid #304460;border-radius:14px;padding:16px 16px 12px}
[data-testid="stMetricLabel"]{color:#bdcbe0}
[data-testid="stMetricValue"]{color:#f2f7ff;font-size:1.85rem}
h1,h2,h3{letter-spacing:-.03em}
</style>
""",unsafe_allow_html=True)
@st.cache_data(show_spinner="Preparing clean order-level data…")
def get_data():
    return load_data()
d,roster,a,customers,quality,cost=get_data()
summary=json.loads((BASE/"results"/"summary.json").read_text())
st.title("🌙 Zippto Night Owl")
st.caption("India AI Open • Executive analytics | 16 weeks, 3 Aug–22 Nov 2026 | All timestamps in IST")
st.markdown("**Decision:** pause universal night free delivery; focus on improving density and contribution margin in the strongest markets.")

st.sidebar.header("Filter analysis")
scope=st.sidebar.radio("Period",["Since launch (weeks 9–16)","All 16 weeks","Pre-launch (weeks 1–8)"])
week_bounds=(9,16) if scope.startswith("Since") else (1,8) if scope.startswith("Pre") else (1,16)
week=st.sidebar.slider("Week range",week_bounds[0],week_bounds[1],week_bounds,key=scope)
cities=st.sidebar.multiselect("City",sorted(d.city.unique()),default=sorted(d.city.unique()))
bands=st.sidebar.multiselect("Hour band (IST)",["00–04 Night","04–06 Early","06–22 Day","22–24 Late"],default=["00–04 Night","04–06 Early","06–22 Day","22–24 Late"])
groups=st.sidebar.multiselect("Experiment group",["control","free_delivery"],default=["control","free_delivery"])
city_store=d.loc[d.city.isin(cities),"store_id"].unique()
store_opts=sorted(city_store)
stores=st.sidebar.multiselect("Drill-down: stores",store_opts,default=store_opts)
filtered=d.loc[d.city.isin(cities)&d.hour_band.isin(bands)&d.week.between(*week)&d.experiment_group.isin(groups)&d.store_id.isin(stores)].copy()
idle=roster.loc[(roster.night_orders==0)&roster.city.isin(cities)&roster.week.between(*week)&roster.store_id.isin(stores)] if "00–04 Night" in bands else roster.iloc[:0]
# In the official data all 896 nights have orders; this is a general zero-volume fallback.
share=a.experiment_group.isin(groups).mean()
idle_cost=float(idle.fixed_cost.sum()*share)
m=summarize(filtered,idle_cost)

def money(x):
    return "—" if pd.isna(x) else "₹"+f"{x:,.2f}"
def pct(x):
    return "—" if pd.isna(x) else f"{x:.2f}%"
def short_money(x):
    return "₹"+f"{x/1e6:,.2f}M" if abs(x)>=1e6 else money(x)
if filtered.empty:
    st.warning("No delivered orders match these filters. Select at least one city, time band, group and store.")
else:
    k=st.columns(3)
    k[0].metric("Delivered orders",f"{m['orders']:,}")
    k[1].metric("GMV",short_money(m["gmv"]))
    k[2].metric("AOV",money(m["aov"]))
    k=st.columns(3)
    k[0].metric("Contribution / order",money(m["cm_per_order"]))
    k[1].metric("Repeat customer rate",pct(m["repeat_pct"]))
    k[2].metric("On-time delivery",pct(m["on_time_pct"]))
    st.caption(f"Net GMV: {short_money(m['net_gmv'])} · Refund rate: {pct(m['refund_pct'])} · Total contribution: {short_money(m['cm_total'])}. Repeat rate = customers with ≥2 orders / customers with ≥1 order in the selected slice.")
    tabs=st.tabs(["Performance","Unit economics","Experiment","Drill-down","Ask the data"])
    with tabs[0]:
        st.subheader("Demand by week and time of day")
        ww=filtered.groupby(["week","band"]).size().rename("orders").reset_index()
        st.altair_chart(alt.Chart(ww).mark_line(point=True).encode(x=alt.X("week:O",title="Week"),y=alt.Y("orders:Q",title="Delivered orders"),color=alt.Color("band:N",title="Period"),tooltip=["week","band","orders"]).properties(height=300),width="stretch")
        col1,col2=st.columns(2)
        with col1:
            st.subheader("Net GMV by city")
            cc=filtered.groupby("city").net_gmv.sum().reset_index()
            st.altair_chart(alt.Chart(cc).mark_bar(cornerRadiusEnd=5,color="#45a6c6").encode(y=alt.Y("city:N",sort="-x",title=None),x=alt.X("net_gmv:Q",title="Net GMV (INR)"),tooltip=["city",alt.Tooltip("net_gmv:Q",format=",.2f")]).properties(height=260),width="stretch")
        with col2:
            st.subheader("Orders by hour (IST)")
            hh=filtered.groupby("hour").size().reindex(range(24),fill_value=0).rename("orders").reset_index()
            hh["period"]=np.where(hh.hour<4,"Night","Day")
            st.altair_chart(alt.Chart(hh).mark_bar().encode(x=alt.X("hour:O",title="Hour"),y="orders:Q",color="period:N",tooltip=["hour","orders"]).properties(height=260),width="stretch")
    with tabs[1]:
        st.subheader("Contribution margin: the cost bridge")
        bridge=pd.DataFrame({"component":["Net revenue","Rider","Packaging","Night store","Contribution"],"INR/order":[m["net_revenue"]/m["orders"],-m["rider_cost"]/m["orders"],-m["packaging_cost"]/m["orders"],-m["store_cost"]/m["orders"],m["cm_per_order"]]})
        bridge["positive"]=bridge["INR/order"]>=0
        st.altair_chart(alt.Chart(bridge).mark_bar().encode(x=alt.X("component:N",sort=list(bridge.component),title=None),y=alt.Y("INR/order:Q"),color=alt.Color("positive:N",scale=alt.Scale(domain=[True,False],range=["#45a6c6","#ea7069"]),legend=None),tooltip=["component",alt.Tooltip("INR/order:Q",format=",.2f")]).properties(height=300),width="stretch")
        st.caption("Revenue = 22% × (GMV − discount) + delivery fee. Rider cost keyed to IST order hour; packaging ₹7. Night store fixed cost ₹2,300 per enabled store-night, including zero-order nights. Actual dataset: no zero-order store-nights.")
        st.subheader("City × hour-band profitability")
        rows=[]
        for (city,band),sub in filtered.groupby(["city","hour_band"]):
            z=idle.loc[idle.city.eq(city),"fixed_cost"].sum()*share if band=="00–04 Night" else 0
            rows.append({"City":city,"Hour band":band,**summarize(sub,z)})
        cm=pd.DataFrame(rows)
        st.altair_chart(alt.Chart(cm).mark_rect().encode(x=alt.X("Hour band:N",sort=["00–04 Night","04–06 Early","06–22 Day","22–24 Late"]),y="City:N",color=alt.Color("cm_per_order:Q",title="INR/order",scale=alt.Scale(scheme="redblue",domainMid=0)),tooltip=["City","Hour band","orders",alt.Tooltip("cm_per_order:Q",format=",.2f")]).properties(height=220),width="stretch")
        st.dataframe(cm[["City","Hour band","orders","gmv","net_revenue","rider_cost","packaging_cost","store_cost","cm_total","cm_per_order","refund_adjusted_cm_per_order"]].round(2),hide_index=True,width="stretch")
    with tabs[2]:
        st.subheader("Randomized experiment | fixed full launch population")
        st.info("Experiment readout uses all 42,000 assigned users, including zero-order users, and is intentionally independent of sidebar filters.")
        counts=pd.read_csv(BASE/"results"/"experiment_counts.csv")
        ex=pd.read_csv(BASE/"results"/"experiment_tests.csv")
        nov=pd.read_csv(BASE/"results"/"novelty.csv")
        st.metric("Night order frequency lift",f"{summary['answers']['12']['lift_pct']:.2f}%")
        st.dataframe(counts,hide_index=True,width="stretch")
        st.dataframe(ex.style.format({x:"{:.4g}" for x in ex.columns if x!="metric"}),hide_index=True,width="stretch")
        nlong=nov.melt(id_vars="week",value_vars=["free_delivery","control"],var_name="Group",value_name="orders_per_user")
        st.altair_chart(alt.Chart(nlong).mark_line(point=True).encode(x="week:O",y=alt.Y("orders_per_user:Q",title="Night orders / assigned user"),color="Group:N",tooltip=["week","Group","orders_per_user"]).properties(height=300),width="stretch")
        st.caption("Frequency lift fades from 36.57% in week 9 to −0.03% in week 16; conversion and AOV differences are not significant. Variable contribution per assigned user declines. 95% confidence intervals and two-sided user-level tests.")
    with tabs[3]:
        st.subheader("Drill-down")
        dimension=st.selectbox("Break down selected orders by",["Store","City","Week","Hour band","Experiment group","Date"])
        key={"Store":"store_id","City":"city","Week":"week","Hour band":"hour_band","Experiment group":"experiment_group","Date":"date"}[dimension]
        entries=[]
        for val,sub in filtered.groupby(key):
            entries.append({dimension:val,**summarize(sub)})
        table=pd.DataFrame(entries)
        st.dataframe(table.round(3),hide_index=True,width="stretch")
        st.download_button("Download drill-down CSV",table.to_csv(index=False),"zippto_drilldown.csv","text/csv")
    with tabs[4]:
        st.subheader("Ask the data")
        st.caption("Deterministic, filter-aware metric lookup; not a generative chatbot.")
        query=st.chat_input("Ask about orders, AOV, margin, repeat, on-time or refunds")
        if query:
            with st.chat_message("user"): st.write(query)
            q=query.lower()
            with st.chat_message("assistant"):
                if "margin" in q or "profit" in q: st.write(f"Contribution per order is {money(m['cm_per_order'])}; total is {short_money(m['cm_total'])}.")
                elif "refund" in q: st.write(f"Refunded GMV is {pct(m['refund_pct'])} of GMV.")
                elif "repeat" in q: st.write(f"Repeat customer rate is {pct(m['repeat_pct'])}.")
                elif "time" in q or "late" in q: st.write(f"On-time delivery rate is {pct(m['on_time_pct'])}.")
                elif "aov" in q or "average" in q: st.write(f"Average order value is {money(m['aov'])}.")
                elif "gmv" in q: st.write(f"Gross GMV is {short_money(m['gmv'])}; net of refunds is {short_money(m['net_gmv'])}.")
                elif "order" in q: st.write(f"{m['orders']:,} delivered orders in the selected slice.")
                else: st.write("Try orders, GMV, AOV, margin, repeat, on-time or refunds.")
        st.subheader("Bonus: four-week demand forecast")
        st.dataframe(pd.read_csv(BASE/"results"/"forecast.csv").round(0),hide_index=True,width="stretch")
        st.caption("Last-four-week average baseline; min/max scenarios, not prediction intervals. Unfiltered launch population.")
with st.expander("Data quality and definitions"):
    st.json(quality,expanded=False)
    st.write("Raw → canonical timezone and city aliases → deduplicate order IDs → remove test orders → link negative refunds to delivered originals → exclude cancellations. All monetary values in INR.")
st.caption("Source: official Zippto Night Owl v1.1 data and cost sheet. See repository notebook and report for methods, caveats, and answers.")
