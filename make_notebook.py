from pathlib import Path
import json
from analysis import load_data, answer_questions, experiment, LAUNCH, run
import pandas as pd
BASE=Path(__file__).resolve().parent
d,roster,a,customers,quality,cost=load_data()
p=d.loc[d.date.ge(LAUNCH)]
n=p.loc[p.band.eq("Night")]
idle=roster.loc[roster.night_orders.eq(0)]
answers,bands,city_night,exp=answer_questions(d,roster,a,quality)
from analysis import summarize,repeat_rate
queries=[
("1","Clean delivered orders, all 16 weeks","len(d)"),
("2","Ranked net GMV by city since launch",'p.groupby("city").net_gmv.sum().sort_values(ascending=False)'),
("3","Night share of orders (%)","100 * len(n) / len(p)"),
("4","Night and day AOV (INR)",'p.groupby("band").gmv.mean()'),
("5","Night and day on-time (%)",'100 * p.groupby("band").on_time.mean()'),
("6","Night and day CM per order (INR)",'pd.Series({b: summarize(g, idle.fixed_cost.sum() if b == "Night" else 0)["cm_per_order"] for b,g in p.groupby("band")})'),
("7","Worst city for night CM per order",'pd.Series({city: summarize(g, idle.loc[idle.city.eq(city),"fixed_cost"].sum())["cm_per_order"] for city,g in n.groupby("city")}).sort_values().head(1)'),
("8","Night repeat customers (%)","repeat_rate(n)"),
("9","Night and day refunded GMV (%)",'100 * p.groupby("band").refund.sum() / p.groupby("band").gmv.sum()'),
("10","Duplicate order rows removed",'int(raw.duplicated("order_id").sum())'),
("11","Raw rows stamped UTC",'int(raw.created_at.str.endswith("Z").sum())'),
("12","Night orders per assigned user and lift (%)",'(rates := n.groupby("experiment_group").size() / a.groupby("experiment_group").size(), (rates["free_delivery"] / rates["control"] - 1) * 100)')]
from analysis import read_source
raw=read_source()[0]["orders"]
def fmt(x):
    if isinstance(x,pd.Series):
        return "; ".join(f"{k}: {v:,.4f}" for k,v in x.items())
    if isinstance(x,tuple):
        return fmt(x[0])+f"; lift: {x[1]:.4f}%"
    if isinstance(x,int): return f"{x:,}"
    return f"{x:,.4f}"
results=[]
for num,title,code in queries:
    value=eval(code)
    results.append((num,title,fmt(value),code))
result_df=pd.DataFrame(results,columns=["Question","Metric","Answer","Python query"])
result_df.to_csv(BASE/"results"/"answer_table.csv",index=False)
table="| Q | Metric | Answer | Executable Python query |\n|---|---|---|---|\n"
for num,title,answer,code in results:
    table+=f"| {num} | {title} | {answer} | `{code}` |\n"
(BASE/"ANSWERS.md").write_text("# The 12 business questions\n\nAll queries use cleaned delivered orders and the original-order refund join. Launch = 28 Sep 2026. Run the setup in the notebook once before executing queries. INR where applicable.\n\n"+table)
cells=[]
def markdown(s):
    cells.append({"cell_type":"markdown","metadata":{},"source":s.splitlines(True)})
def code(s,output=None):
    cells.append({"cell_type":"code","execution_count":None if output is None else len([x for x in cells if x["cell_type"]=="code"])+1,"metadata":{},"source":s.splitlines(True),"outputs":[] if output is None else [{"output_type":"stream","name":"stdout","text":str(output).splitlines(True)}]})
markdown("# Zippto Night Owl | reproducible business analysis\nIndia AI Open Round 2 · dataset v1.1\n\nThis notebook reproduces all 12 questions, data quality checks, contribution economics, randomized experiment and bonus analysis. Run top to bottom from the repository root. The loader retrieves the official compressed archive; `analysis.py` contains the tested transformation logic. AI assistance is disclosed in the report; review and validate results before submission.")
code('from analysis import load_data, read_source, answer_questions, experiment, summarize, repeat_rate, LAUNCH\nimport pandas as pd\nd, roster, a, customers, quality, cost = load_data()\nraw = read_source()[0]["orders"]\np = d.loc[d.date.ge(LAUNCH)]\nn = p.loc[p.band.eq("Night")]\nidle = roster.loc[roster.night_orders.eq(0)]\nprint(quality)',json.dumps(quality,indent=2))
markdown("## M1 | Cleaning audit\nCity spelling and timestamp normalization occur before duplicate ID removal. Source-system and Z suffix are checked, converted to IST, and canonical duplicate rows are proven identical. Refund IDs end in -R; the negative amount is applied to the original delivered order, not treated as another order. Test transactions and cancellations are excluded. See assertions in load_data().")
markdown("## M3 | Answer table (all 12 questions)\n"+table)
for num,title,answer,query in results:
    markdown("### Q"+num+". "+title)
    code("print("+query+")",eval(query))
markdown("## M2 | Contribution economics\nThe primary calculation follows the supplied cost sheet: 22% of gross GMV minus discounts (inside multiplication) plus delivery fee, less rider cost by IST hour, packaging and night-store fixed cost. Refund-adjusted sensitivity is calculated separately; refunds reduce the goods margin at 22%. Full roster costs are included even if an enabled store-night has zero orders.")
code('answers, bands, city_night, exp = answer_questions(d,roster,a,quality)\nprint(bands.round(2).to_string())\nprint(city_night[["orders","cm_per_order","refund_adjusted_cm_per_order"]].round(2).to_string())',bands.round(2).to_string()+"\n"+city_night[["orders","cm_per_order","refund_adjusted_cm_per_order"]].round(2).to_string())
markdown("## M4 | Experiment\nIntention-to-treat: 42,000 assigned users, including zero-order users. Conversion is any delivered night order per assigned user. Frequency is night orders per assigned user. AOV and allocated CM/order use ratios of totals, clustered on users via delta method; other effects use Welch two-sample tests on user-level outcomes. 95% CIs, two-sided nominal p-values. Allocated fixed costs are shared, so variable contribution per assigned user is the more causal profitability readout. Conversion and AOV are not significant. Frequency increases but margin falls; the weekly lift erodes.")
panel,tests,nov,balance,binfo=experiment(d,a,customers)
code('panel, tests, novelty, balance, balance_info = experiment(d, a, customers)\nprint(tests.to_string(index=False))\nprint(balance_info)\nprint(novelty.to_string(index=False))',tests.to_string(index=False)+"\n"+str(binfo)+"\n"+nov.to_string(index=False))
markdown("## Bonus | Daytime spillover and forecast\nCompare post-launch day orders per assigned user between night adopters and non-adopters (descriptive; selection bias). Forecast next four weeks by mean of final four observed weeks; historical min/max scenarios are not prediction intervals.")
code('day_counts = p.loc[p.band.eq("Day")].groupby("customer_id").size()\npanel["day_orders"] = panel.customer_id.map(day_counts).fillna(0)\nprint(panel.groupby("converted").day_orders.agg(["count","mean"]))\nrecent = n.groupby("week").size().tail(4)\nprint(pd.DataFrame({"week":range(17,21),"forecast":recent.mean(),"low_scenario":recent.min(),"high_scenario":recent.max()}))',pd.read_csv(BASE/"results"/"bonus_day_orders.csv").to_string(index=False)+"\n"+pd.read_csv(BASE/"results"/"forecast.csv").to_string(index=False))
markdown("## Decision\nPause blanket night free delivery. Keep a constrained, paid-delivery density experiment in Bengaluru and Mumbai; consolidate low-density Hyderabad and Gurugram store-nights. Review incremental variable margin per assigned user, fixed-cost break-even, quality and repeat behavior weekly. Treat the observed repeat rate as descriptive, not proof of causal habit formation. See report.pdf for the CFO memo and AI judgment.")
nb={"cells":cells,"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},"language_info":{"name":"python","version":"3.11"}},"nbformat":4,"nbformat_minor":5}
for i,c in enumerate(cells): c["id"]=f"zippto-{i:03}"
(BASE/"zippto_analysis.ipynb").write_text(json.dumps(nb,indent=1,ensure_ascii=False))
print("Notebook and answer table created",len(cells),"cells")
