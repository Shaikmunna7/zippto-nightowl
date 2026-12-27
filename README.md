# Zippto Night Owl Analytics

**India AI Open 2026 · Round 2 · Data Analyst (Gen AI)**

Should Zippto keep midnight grocery delivery, and should it waive delivery fees? This project analyzes the official **Zippto Night Owl v1.1** 16-week order dataset using reproducible Python and a Streamlit decision dashboard.

## Executive decision

Pause universal free night delivery; prioritize a constrained, paid-delivery density pilot in Bengaluru and Mumbai and consolidate low-density coverage in Hyderabad and Gurugram.

| Post-launch metric | Day | Night |
|---|---:|---:|
| Delivered orders | 144,383 | 29,343 |
| AOV (INR) | 575.30 | 475.08 |
| Contribution/order (INR) | 97.17 | -21.52 |
| On-time | 66.58% | 80.31% |
| Refund rate | 1.81% | 2.72% |

Night repeat rate: **85.72%**. Free-delivery frequency lift: **14.85%**; variable contribution per assigned user falls **INR 12.48** (95% CI: −14.16 to −10.80).

## Deliverables

- [Report and one-page CFO memo](report.pdf) — M1–M7, answer table, experiment and bonus.
- [Reproducible notebook](zippto_analysis.ipynb) — data cleaning, all 12 queries, methodology.
- [12 business questions and executable queries](ANSWERS.md)
- [Cleaning and unit economics pipeline](analysis.py)
- [Exact results](results/summary.json) and supporting result CSVs.
- [Streamlit dashboard](app.py) — launch through Streamlit Community Cloud or locally.

## Run locally

Python 3.10+ recommended.

```bash
pip install -r requirements.txt
python analysis.py
python verify.py
streamlit run app.py
```

Open the notebook from the project root in Jupyter or VS Code. The loader downloads the official compressed dataset from the competition brief. Optionally put a local copy at `data/zippto_night_owl_v1.1.zip` for offline execution; the raw archive is not redistributed in this repository.

## Data and definitions

- Raw rows: 340,249; duplicate order rows removed: 3,702; unique test orders removed: 900; linked refund rows: 10,005; cancellations: 8,661; cleaned delivered orders: 316,981.
- Night: 00:00–04:00 IST (exclusive end); launch: 28 September 2026; observation window: 3 Aug through 22 Nov 2026.
- Refunds are separate negative rows posted six hours after the original order; sum by base order ID and assign to original order. Gross GMV is original delivered GMV; net GMV is gross GMV less refunds.
- Primary CM follows the supplied cost sheet: 22% × (GMV − discount) + delivery fee − rider cost by IST hour − packaging − full night-store cost. Refund-adjusted sensitivity is calculated separately.
- Cost ledger: all 16 enabled stores × 56 nights × INR 2,300 = INR 2,060,800. Zero-order store-nights would still incur cost. There are none in the official data.
- Experiment: ITT across all 42,000 assigned users, including zero orders; user-level Welch tests and clustered ratio inference, 95% confidence intervals; weekly novelty check.
- Dashboard filters affect the operational metrics; full-cohort experiment and forecast deliberately stay independent of filters.

## Verification and AI disclosure

The initial AI-assisted ratio p-value implementation incorrectly tested centered influences; this was caught through CI/p-value consistency and fixed to test the observed ratio difference. The code includes data-quality and cost assertions, with additional independent SQL verification in `verify.py`. AI assisted the code, report and dashboard. See the report for assumptions and limitations; the participant should review and independently verify before making any self-analysis attestation.

Source: official competition dataset and supplied cost sheet. No external account credentials are included.
