from pathlib import Path
import json, html
import pandas as pd
import numpy as np
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
BASE=Path(__file__).resolve().parent
R=BASE/"results"
fontpath=Path("/usr/share/fonts/truetype/dejavu")
for name, file in [("DVS","DejaVuSans.ttf"),("DVS-Bold","DejaVuSans-Bold.ttf"),("DVM","DejaVuSansMono.ttf")]:
    pdfmetrics.registerFont(TTFont(name,str(fontpath/file)))
pdfmetrics.registerFontFamily("DVS",normal="DVS",bold="DVS-Bold",italic="DVS",boldItalic="DVS-Bold")
navy=colors.HexColor("#13243d");teal=colors.HexColor("#087e86");muted=colors.HexColor("#52647a");light=colors.HexColor("#edf3f6");line=colors.HexColor("#d5e1e7");red=colors.HexColor("#bb514c")
styles={
 "kicker":ParagraphStyle("kicker",fontName="DVS-Bold",fontSize=10,leading=14,textColor=teal,spaceAfter=5),
 "title":ParagraphStyle("title",fontName="DVS-Bold",fontSize=24,leading=29,textColor=navy,spaceAfter=10),
 "h":ParagraphStyle("h",fontName="DVS-Bold",fontSize=13,leading=17,textColor=navy,spaceBefore=12,spaceAfter=6),
 "body":ParagraphStyle("body",fontName="DVS",fontSize=10,leading=15,textColor=navy,spaceAfter=8),
 "small":ParagraphStyle("small",fontName="DVS",fontSize=8.4,leading=12,textColor=muted,spaceAfter=7),
 "cell":ParagraphStyle("cell",fontName="DVS",fontSize=8.2,leading=11,textColor=navy),
 "head":ParagraphStyle("head",fontName="DVS-Bold",fontSize=8.2,leading=11,textColor=colors.white),
 "code":ParagraphStyle("code",fontName="DVM",fontSize=7.1,leading=10,textColor=navy,wordWrap="CJK")
}
def para(s,style="body"):return Paragraph(s,styles[style])
def esc(s):return html.escape(str(s))
story=[]
def add(s,style="body"):story.append(para(s,style))
def title(k,t):add(k,"kicker");add(t,"title")
def head(s):add(s,"h")
def table(headers,rows,widths,codecols=()):
    data=[[para(esc(x),"head") for x in headers]]
    for row in rows:
        data.append([para(esc(x),"code" if i in codecols else "cell") for i,x in enumerate(row)])
    tb=Table(data,colWidths=widths,repeatRows=1,hAlign="LEFT")
    tb.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),navy),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,light]),("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),7),("RIGHTPADDING",(0,0),(-1,-1),7),("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),("LINEBELOW",(0,0),(-1,0),.6,line),("LINEBELOW",(0,-1),(-1,-1),.5,line)]))
    story.append(tb);story.append(Spacer(1,9))
def page():story.append(PageBreak())
s=json.loads((R/"summary.json").read_text());q=s["quality"];ans=s["answers"];b=s["balance"]
bands=pd.read_csv(R/"day_night.csv",index_col=0);city=pd.read_csv(R/"city_night.csv",index_col=0)
tests=pd.read_csv(R/"experiment_tests.csv");nov=pd.read_csv(R/"novelty.csv");hourly=pd.read_csv(R/"hour_band.csv")
answers=pd.read_csv(R/"answer_table.csv")
# CFO memo, one page.
title("ZIP P TO  /  INDIA AI OPEN  /  ROUND 2","Night Owl: decision memo")
add("<b>TO:</b> CFO and Growth Leadership &nbsp;&nbsp; <b>DATE:</b> 27 December 2026<br/><b>SUBJECT:</b> Night delivery economics and the free-delivery experiment","small")
head("Decision")
add("<b>Do not scale or continue universal night free delivery.</b> Retain a limited paid-delivery pilot in Bengaluru and Mumbai, and consolidate low-density night coverage in Hyderabad and Gurugram. Reassess weekly using incremental contribution per assigned customer and store-night break-even.")
head("Three pieces of evidence")
table(["Evidence","What the data says"],[
("01  Economics","Night losses: ₹631,513 over 56 nights, or −₹21.52/order; day earns ₹97.17/order. All four cities are negative at night; Hyderabad is worst per order (−₹52.14)."),
("02  Demand is real, but not enough","29,343 night deliveries (16.89% of launch orders); 85.72% of night buyers return at least once. Night on-time is 80.31%, but AOV is ₹475.08 versus day ₹575.30."),
("03  The waiver boosts volume, not value","Free delivery increases orders per assigned user by 14.85% (0.7467 vs 0.6501; p=1.66e-10), but variable contribution falls ₹12.48 per assigned user (95% CI −₹14.16 to −₹10.80). Week 16 lift is essentially zero.")],[120,399])
head("Actions and guardrails")
add("• Stop the blanket fee waiver; test a minimum-basket threshold or targeted incentives rather than free delivery for all.<br/>• Consolidate night coverage in low-density catchments. Bengaluru is close to break-even (−₹1.77/order) and Mumbai is next (−₹9.41/order).<br/>• Require positive store-night contribution, no material on-time deterioration, and stable repeat behavior before expanding.")
head("Risks and uncertainties")
add("The 8-week experiment may contain novelty and spillover effects; repeat rate is descriptive, not causal habit evidence. The cost sheet excludes broader overhead, and actual refund accounting may further reduce contribution. Consolidation may reduce service coverage and order volume; test it with a holdout.")
add("Source: official Zippto Night Owl v1.1 dataset, 3 Aug–22 Nov 2026. Launch window: 28 Sep–22 Nov. All amounts INR.","small")

page();title("M1  /  DATA QUALITY","One transaction, one record")
add("The order ledger mixes duplicate rows, city aliases, UTC and IST stamps, test transactions and separately posted refunds. Cleaned orders are delivered, non-test records with normalized city and IST order timestamp. Refunds are linked by original order ID.")
table(["Issue","Rows affected","Fix and result"],[
("Raw input","340,249","Read official orders.csv; retain raw counts."),
("City aliases","102,359 raw; 101,238 unique","Normalize 13 spellings into four canonical cities; zero unknown aliases. Validate against store city."),
("Mixed time zones","102,224 raw; 101,137 unique UTC","legacy_pos Z timestamps converted +5:30; app timestamps already IST. Zero suffix/source mismatches."),
("Duplicate order IDs","3,702 (1,133 exact raw copies)","Canonical city/time comparisons prove duplicates otherwise identical. Keep one per order ID; 336,547 rows remain."),
("Test orders","917 raw; 900 unique","Remove is_test=True, leaving 335,647 production rows."),
("Refund transaction rows","10,005 non-test unique","Strip -R suffix, sum negative GMV as positive refunded amount and attach to original order; zero unmatched or over-refunds. Refund rows are not orders."),
("Cancelled orders","8,661 production","Exclude cancelled records from delivered-order KPIs."),
("Missing promo and delivery values","280,899 null raw promos; 18,921 null delivered_minutes","Null promo means no code; no numeric imputation. Null delivery times are on non-delivered rows; zero among cleaned delivered records."),
("Clean deliveries","316,981","340,249 − 3,702 − 900 − 10,005 − 8,661 = 316,981.")],[110,107,302])
head("Why timestamp and refund assignment matters")
add("Refunds in this data are posted six hours after purchase, so their own timestamps are not valid for cohorting. Attach each to its original delivered order, then classify the original time (00:00 ≤ hour &lt; 04:00 IST). Gross GMV is positive order GMV; net GMV = GMV − linked refunds.")
add("All cleaned orders are within the 16-week window, have known customer/store/rider keys, non-null delivery minutes and valid 24-hour rider costs. There are no remaining duplicate order IDs. Raw UTC count is calculated before deduplication, as asked.","small")

page();title("M2  /  UNIT ECONOMICS","Delivery density drives the loss")
add("<b>Primary formula (per the supplied cost sheet):</b> net revenue = 0.22 × (GMV − discount) + delivery fee. Contribution = net revenue − hourly rider cost − ₹7 packaging − allocated night-store cost. Refund-adjusted CM is a separate sensitivity (subtract 22% × refund).")
table(["Per-order bridge (INR)","Day","Night"],[
("Gross AOV",f"{bands.loc['Day','aov']:.2f}",f"{bands.loc['Night','aov']:.2f}"),
("Net revenue",*[f"{bands.loc[x,'net_revenue']/bands.loc[x,'orders']:.2f}" for x in ("Day","Night")]),
("Rider cost",*[f"{bands.loc[x,'rider_cost']/bands.loc[x,'orders']:.2f}" for x in ("Day","Night")]),
("Packaging cost","7.00","7.00"),
("Night store cost",*[f"{bands.loc[x,'store_cost']/bands.loc[x,'orders']:.2f}" for x in ("Day","Night")]),
("Contribution / order",*[f"{bands.loc[x,'cm_per_order']:.2f}" for x in ("Day","Night")]),
("Refund-adjusted CM / order",*[f"{bands.loc[x,'refund_adjusted_cm_per_order']:.2f}" for x in ("Day","Night")])],[259,130,130])
head("Margin per order by city and hour band")
pivot=hourly.pivot(index="city",columns="hour_band",values="cm_per_order")
rows=[]
for c in sorted(pivot.index):
    rows.append([c,f"{pivot.loc[c,'00–04 Night']:.2f}","No orders",f"{pivot.loc[c,'06–22 Day']:.2f}",f"{pivot.loc[c,'22–24 Late']:.2f}"])
table(["City","00–04","04–06","06–22","22–24"],rows,[135,96,96,96,96])
head("Store-night ledger and break-even")
add("16 enabled stores × 56 nights × ₹2,300 = ₹2,060,800 fixed cost. The roster is built independent of orders, then left-joined to delivered night counts: 896 store-nights; zero zero-order nights in this dataset. For zero-order nights, the fixed cost would still be deducted at the corresponding aggregate.")
add("Night variable CM before fixed cost is ₹48.71/order; break-even is approximately 47.2 orders/store-night versus 32.75 observed. Bengaluru and Mumbai have higher densities than the other cities, lending support to a targeted pilot.")
add("Night total CM = −₹631,513; day total CM = ₹14,030,314. Primary cost-sheet definition shown; accounting sensitivity worsens night CM to −₹24.36/order. No operating overhead beyond the supplied cost sheet is included.","small")

for start,end in [(0,6),(6,12)]:
    page();title("M3  /  BUSINESS QUESTIONS",f"Answer table  |  Q{start+1}–Q{end}")
    add("Executable pandas queries below use the notebook's setup: d = cleaned deliveries; p = since launch; n = post-launch night deliveries; a = assignments; idle = zero-order store-night ledger. Full precision is retained in calculations.","small")
    rr=[]
    for _,x in answers.iloc[start:end].iterrows():
        rr.append([f"Q{x['Question']}  {x['Metric']}",x["Answer"],x["Python query"]])
    table(["Question","Answer","Query"],rr,[140,145,234],codecols=(2,))
    add("Percentages are reported in percentage units, GMV and margins in INR, frequency in orders per assigned user. See zippto_analysis.ipynb and results/answer_table.csv for reproducible output.","small")

page();title("M4  /  EXPERIMENT","Free delivery is not paying back")
head("Randomization check and method")
add("Intention-to-treat (ITT): 21,098 free-delivery vs 20,902 control assigned users, including users with zero observed orders. Sample-ratio mismatch test p=0.339; city balance χ² p=0.492; pre-launch average orders 3.408 vs 3.414 (Welch p=0.826, standardized difference −0.002). No detected imbalance is not proof of perfect randomization.")
add("Conversion is a user with ≥1 night order; frequency is night orders/assigned user. Welch tests use user-level outcomes. AOV and CM/order are ratios of totals with user-cluster delta-method CIs. All intervals 95%, tests two-sided, nominal without multiplicity correction.")
rr=[]
for _,x in tests.iterrows():
    rr.append([x.metric.replace("Night ","").replace("allocated ","alloc. ").replace("assigned user","user"),
               f"{x.free_delivery:.4f}",f"{x.control:.4f}",f"{x.difference:+.4f}",f"[{x.ci_low:+.4f}, {x.ci_high:+.4f}]",f"{x.p_value:.2g}"])
table(["Metric","Free","Control","Difference","95% CI","p"],rr,[126,67,67,76,125,58])
head("Interpretation")
add("Free delivery generated 15,754 night orders (0.7467/user) versus 13,589 (0.6501/user), +14.85% relative lift. Conversion is +0.35 percentage points (not significant); AOV differs by ₹0.99 (not significant). Variable contribution/user falls ₹12.48, despite more orders. Allocated CM/order is −₹32.91 vs −₹8.31; fixed costs are shared and the allocation itself is not a causal incremental cost.")
head("Novelty and durability")
add("Lift starts at +36.57% in week 9 and ends at −0.03% in week 16. The treatment-control difference in last four weeks minus first four weeks is −0.04768 night orders/user (95% CI −0.06371 to −0.03166; p=5.47e-9). This is consistent with a waning novelty effect, rather than durable extra frequency.")
add("Experiment limitations: eight weeks, possible interference or capacity effects, shared fixed-cost allocation, nominal multiple tests and no session/exposure data. Conversion is assigned-user order incidence, not session conversion.","small")

page();title("M4 + BONUS  /  BEHAVIOR","Demand and durability")
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10})
fig,ax=plt.subplots(figsize=(7.2,2.6),dpi=140)
ax.axhline(0,color="#a7b4c1",lw=.8);ax.plot(nov.week,nov.lift_pct,marker="o",color="#087e86",lw=2.1);ax.fill_between(nov.week,0,nov.lift_pct,color="#087e86",alpha=.09)
ax.annotate("36.6%",(9,nov.lift_pct.iloc[0]),xytext=(8,8),textcoords="offset points",color="#13243d");ax.annotate("−0.03%",(16,nov.lift_pct.iloc[-1]),xytext=(-45,12),textcoords="offset points",color="#13243d")
ax.set_xticks(range(9,17));ax.set_xlabel("Post-launch week");ax.set_ylabel("Frequency lift (%)");ax.spines[["top","right"]].set_visible(False);ax.grid(axis="y",alpha=.18);fig.tight_layout()
fig.savefig("/tmp/zippto_novelty.png",bbox_inches="tight");plt.close(fig)
story.append(Image("/tmp/zippto_novelty.png",width=500,height=181))
add("Weekly lift = free-delivery orders per assigned user / control orders per assigned user − 1. By week 16, the observed lift is approximately zero; the chart is descriptive, not a prediction.","small")
head("Bonus  |  Daytime spillover")
add("Night adopters (8,968 users) averaged 3.439 post-launch day orders; non-adopters (33,032 users) averaged 3.437. The difference is negligible and observational (adoption is self-selected), not a causal effect of night delivery.")
head("Bonus  |  Four-week forecast")
table(["Future week","Orders forecast","Low scenario","High scenario"],[[str(i),"3,570","3,538","3,637"] for i in range(17,21)],[135,128,128,128])
add("Baseline: average night orders over weeks 13–16. Low/high are empirical recent min/max, not statistical confidence intervals. Assumes unchanged coverage and pricing; recalibrate after modifying the delivery waiver.")
head("M5  |  Dashboard")
add("The Streamlit dashboard provides orders, GMV, AOV, CM/order, repeat rate and on-time %, filtered by city, hour band, week, experiment group and store. Drill-down tables export CSV. Experiment tests stay on the full randomized cohort to preserve denominators. An additional deterministic ask-the-data interface answers supported metric questions.")

page();title("M7  /  AI JUDGMENT","Verification is part of the analysis")
head("Where AI helped")
add("An AI assistant helped generate the Python cleaning pipeline, analytical queries, randomized-experiment calculations, charts, Streamlit UI, report draft, and validation assertions. The dataset, cost rules and question definitions are from the official challenge, not fabricated by AI.")
head("How the work was checked")
add("• Reconciled raw counts against delivered, refund, cancelled, test and duplicate records.<br/>• Verified UTC source-system agreement; proved duplicate records identical after timestamp and city normalization.<br/>• Checked every refund links to a delivered original, no refund exceeds original GMV, and all keys and costs match dimensions.<br/>• Constructed a complete 896-row store-night roster and reconciled allocated plus idle fixed cost to ₹2,060,800.<br/>• Ran the 12 queries against the source data, checked confidence intervals against p-values, and tested the Streamlit app's default load.")
head("One actual AI mistake and correction")
add("The first implementation of the delta-method ratio test calculated a p-value from the mean difference of centered influence values. It returned p≈1 even though the allocated-margin confidence interval excluded zero. This inconsistency was detected during output review. The corrected test uses <b>observed ratio difference ÷ standard error</b> with Welch/Satterthwaite degrees of freedom. AOV p=0.708; allocated CM/order p≈1.18×10<super>−204</super>. The corrected code and results are included.")
head("Limitations and decisions to verify")
add("The cost sheet explicitly defines net revenue using GMV less discount, not refund-adjusted GMV; the primary metric follows that definition. A sensitivity subtracts the goods margin on refunds, not the full refund cash. The correct accounting interpretation should be confirmed with finance. Novelty analysis is descriptive apart from the early/late contrast, and the bonus forecast is a simple scenario baseline.")
head("Reproduce and explain")
add("Run <b>python analysis.py</b> to regenerate all results; then execute <b>zippto_analysis.ipynb</b> top to bottom and launch <b>streamlit run app.py</b>. Review methodology and results personally before submitting the competition's self-analysis attestation. AI assistance is disclosed and no independent user review is claimed.")
add("Source: Zippto Night Owl dataset v1.1, README.md, questions.md, cost_sheet.json, cost_rider_by_hour.csv, orders and dimensions provided in the archive. Data period: 3 Aug–22 Nov 2026; post-launch: 28 Sep–22 Nov 2026.","small")
def footer(c,doc):
    w,h=A4;c.setStrokeColor(line);c.line(38,36,w-38,36);c.setFont("DVS",8);c.setFillColor(muted);c.drawString(38,23,"ZIP P TO  /  NIGHT OWL  •  INDIA AI OPEN");c.drawRightString(w-38,23,f"{doc.page:02}")
doc=SimpleDocTemplate(str(BASE/"report.pdf"),pagesize=A4,leftMargin=38,rightMargin=38,topMargin=34,bottomMargin=48,title="Zippto Night Owl | Analytics and CFO Memo",author="India AI Open Round 2")
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print("Created report.pdf")
