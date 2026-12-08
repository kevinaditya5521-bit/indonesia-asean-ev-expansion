# Indonesia vs ASEAN EV Expansion — double down at home, or expand?

**An EV brand selling in Indonesia has budget for one market direction in 2027–2028: strengthen Indonesia or enter Thailand, Viet Nam, Malaysia or Singapore.**
This project turns that question into five data questions, answers them with SQL, a global forecasting model (XGBoost, 57 countries) and clustering,
and combines everything into a weighted score that is stress-tested before a recommendation is made.

**Answer:** strengthen Indonesia. On market data alone, Indonesia and Thailand are a **statistical tie**, but Indonesia is almost always in the top two.
The recommendation therefore rests on the **home-market advantage**, which is an unmeasured assumption. The next step is to measure Thailand's entry cost.

> The company (PT Arunika Motor Indonesia) is **fictional**. Data: [Ember — Monthly EV Sales Data](https://ember-energy.org/data/monthly-ev-sales-data) (CC BY 4.0), downloaded 2026-11-30.

**Read next:** [Executive summary (EN)](reports/executive_summary_en.md) · [Ringkasan eksekutif (ID)](reports/executive_summary.md) · [Slides (PDF)](reports/slides.pdf) · [Validation scripts](reports/review/README.md)

---

## Key results

| Country | EV sales, last 12m | EV share | Forecast next 12m (80% range) | Growth | Non-EV headroom | Adoption stage | Score |
|---|---|---|---|---|---|---|---|
| **Indonesia** | 183k | 27% | 256k (174–402k) | +40% | 485k | surging* | **0.800** |
| Thailand | 224k | 32% | 299k (193–494k) | +34% | 470k | surging* | **0.758** |
| Malaysia | 72k | 8% | 98k (75–147k) | +37% | 820k | early | 0.624 |
| Viet Nam | 253k | 47% | 307k (176–609k) | +22% | 286k | surging | 0.516 |
| Singapore | 35k | 63% | 44k (34–58k) | +24% | 21k | surging | 0.327 |

\*Fragile label in the bootstrap stability test (Indonesia 51%, Thailand 37%). Latest month: Oct 2026 (Thailand & Viet Nam: Sep 2026). Weights: market size 30%, growth 20%, headroom 20%, adoption stage 15%, risk 15%.

**How sure are we?**

| Test | Result |
|---|---|
| Forecast uncertainty propagated into the score | **P(Indonesia > Thailand) = 0.50** (independent errors) – **0.73** (common shock) → tie |
| Gap in EV units | Indonesia stays first unless its forecast falls by more than ~6,700 EVs (2.6%); forecast error is ~28% |
| 10,000 random weightings, uniform prior | Rank 1: Indonesia 60% · Malaysia 20% · Thailand 16% · top-2 Indonesia 95% |
| 10,000 random weightings, prior centred on base weights | Rank 1: Indonesia 83% · Thailand 14% · top-2 Indonesia 99.9% |
| 10 method scenarios (24-month horizon, expected stage score, naive forecast for Thailand, …) | Indonesia first in 9/10, always top-2; Thailand wins only with the earlier model version (v1) |
| Earlier model version (v1, one-year seasonality) | Order reversed (Thailand 0.811 vs Indonesia 0.796), which itself shows the two are tied |

![Priority score](reports/figures/05_score_breakdown.png)
![Sensitivity: two weight priors](reports/figures/05_sensitivity_rank1.png)

---

## Business questions

| # | Question | Method | Notebook |
|---|---|---|---|
| P1 | How big and how fast is each ASEAN EV market today? | SQL views | [02](notebooks/02_market_today_and_headroom.ipynb) |
| P2 | How large will each EV market be in 12–24 months, and how sure are we? | Global XGBoost (quantile loss) vs two baselines | [03](notebooks/03_forecasting.ipynb) |
| P3 | Which adoption stage is each country in — early, surging or mature? | K-Means on 54 countries + bootstrap | [04](notebooks/04_clustering.ipynb) |
| P4 | Combining everything: Indonesia or country X? Does it hold if the weights change? | Weighted score, two weight priors, forecast-uncertainty test, break-even | [05](notebooks/05_scoring_and_recommendation.ipynb) |
| P5 | How many non-EV cars are still sold per year (headroom)? | SQL views | [02](notebooks/02_market_today_and_headroom.ipynb) |

Data quality and cleaning decisions: [notebook 01](notebooks/01_eda_and_cleaning.ipynb).

## Method highlights

- **Database layer:** raw CSV → `raw` schema (as-is) → `analytics` schema (monthly, detail rows only, so aggregates are never double counted) → reusable views.
  Rolling windows use calendar `RANGE`, so a missing month cannot stretch a 12-month window. View numbers match Ember's own columns (max difference 0.005 pp).
- **Forecasting (P2):**
  - One global model trained on the monthly panel of 57 countries; direct multi-horizon; scale-free log-ratio target; leakage-safe features.
  - Seasonality is the average of the same month over up to 3 years, so a one-off policy spike is not repeated in full.
  - **Rolling-origin back-test** with 19 origins: beats the seasonal-naive baseline in all 5 countries (12-month-total MAPE 16–32% vs 34–58%); for Thailand it only narrowly beats "same as last month" (~3%).
  - Prediction intervals are calibrated per country to 80% back-test coverage. The model tends to under-forecast (−10% to −31%).
- **Clustering (P3):** 4 features, winsorised + standardised, k = 3 for interpretability (silhouette is low for every k, 0.27–0.34). A bootstrap shows the Indonesia and Thailand labels are fragile, so an expected (bootstrap-weighted) stage score is used as an official scenario.
- **Decision (P4):**
  - Five criteria with explicit direction (risk: wider interval → lower score) and min-max normalisation.
  - Sensitivity: equal weights, ±10-point shifts, 10,000 Dirichlet weight draws with two priors, 10 method scenarios.
  - Forecast uncertainty is propagated into the score, and a break-even "home-market bonus" is computed.
- **Validation:**
  - Every key number was recomputed from the raw CSV with separate code; a look-ahead test corrupted all post-origin data with no change in predictions.
  - Two bugs (unsorted SQL in charts, a wrong bonus-to-EV conversion) and several overstated claims were found and fixed, and the model was revised (v2). Scripts: [reports/review/](reports/review/README.md).

![Forecast](reports/figures/03_forecast_asean.png)

## Dashboard (Power BI, PBIP format)

Three pages (market today · forecast · score & recommendation), stored as a text-based **Power BI Project** in [`dashboard/`](dashboard/):
semantic model with 10 tables, 8 relationships and 30 DAX measures, plus a 3-page report. Open `dashboard/ev_expansion.pbip` in Power BI Desktop, set the `DataFolder` parameter and click **Refresh**.
See the [dashboard guide](dashboard/README.md) for opening, the data-folder parameter and screenshots.
The `.pbix` file is not committed.

![Dashboard page 1: market today](dashboard/screenshots/01-market-today.png)
![Dashboard page 2: forecast](dashboard/screenshots/02-forecast.png)
![Dashboard page 3: score and recommendation](dashboard/screenshots/03-recommendation.png)

## Repository structure

```
├── data/raw/             Ember CSVs (never edited)
├── data/processed/       16 tidy output tables (see data/processed/DATA_DICTIONARY.md)
├── sql/                  01_schema · 02_transform · 03_views · 04_business_questions
├── src/                  db · load_data · forecasting · scoring · viz · run_pipeline
├── notebooks/            01 EDA → 02 P1/P5 → 03 forecasting → 04 clustering → 05 scoring
├── dashboard/            Power BI project (PBIP) + guide
├── reports/              executive summary (ID/EN) · slides.pdf · figures/ · review/ (validation scripts)
└── docs/                 project brief
```

## How to run

Requires Python 3.11+ (developed on 3.13, Windows).

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-lock.txt
.venv\Scripts\python src\run_pipeline.py
```

`run_pipeline.py` builds the database from `data/raw/`, then executes all five notebooks in order (about 4–7 minutes).
Charts go to `reports/figures/`, and tables to `data/processed/` (described in the [data dictionary](data/processed/DATA_DICTIONARY.md)).
Optional, after the pipeline, re-check the key numbers with separate code:

```powershell
.venv\Scripts\python reports\review\review_checks.py
```

**Database engine:** DuckDB by default (a local file, no server). The SQL is written to also run on PostgreSQL: create a database `ev_market`,
copy `.env.example` to `.env`, set `DB_BACKEND=postgres` and your credentials, then run the same command (not yet tested on PostgreSQL).

## Limitations

- Ember counts **new registrations**; figures can differ from industry wholesales (e.g. Gaikindo). Data can be revised, and the latest month differs by country.
- Price, brand competition, charging infrastructure, policy and **market-entry costs** are not in the data, yet they matter a lot for a real entry decision.
- Short history for Singapore and Viet Nam (since Jan 2023): less certain forecasts, and their 13–24-month intervals are too narrow in the back-test.
- The model tends to under-forecast; interval calibration is in-sample; the 19 back-test origins overlap (≈2 independent periods).
- Clusters are weakly separated; the Indonesia and Thailand labels are fragile.
- The Indonesia–Thailand order is sensitive to small forecast changes (min-max normalisation magnifies small gaps); weights are subjective.
- Other countries' adoption paths do not guarantee ASEAN will follow them.

## License and attribution

Code: [MIT](LICENSE). Data: © Ember, [Monthly EV Sales Data](https://ember-energy.org/data/monthly-ev-sales-data), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The tables in `data/processed/` are derived from Ember data. The company in the scenario is fictional.
