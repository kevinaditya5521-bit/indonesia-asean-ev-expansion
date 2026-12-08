# Dashboard — Power BI Project (PBIP)

The dashboard is stored as a **PBIP (Power BI Project)**: a set of text (JSON) files instead of one binary `.pbix` file,
so it can be reviewed and diffed in git. The `.pbix` file is **not** committed (it is in `.gitignore`).

Labels on the report pages and the measure names are in Indonesian, because the dashboard is written for an Indonesian audience.

---

## 1. Folder contents

```
dashboard/
├── ev_expansion.pbip                      ← open this file in Power BI Desktop
├── ev_expansion.SemanticModel/
│   ├── definition.pbism
│   └── model.bim                          ← data model: 10 tables, 8 relationships, 30 DAX measures, Power Query queries
├── ev_expansion.Report/
│   ├── definition.pbir
│   └── report.json                        ← 3 report pages
├── screenshots/                           ← one screenshot per page (01-market-today, 02-forecast, 03-recommendation)
└── README.md                              ← this file
```

## 2. Data model (summary)

- **Data source:** the CSV files in `data/processed/`, read through the Power Query parameter **`DataFolder`**.
- **Dimensions:** `Country` (5 ASEAN countries + World, sorted Indonesia → Singapore → World) and `Calendar` (monthly, Jan 2018–Dec 2028).
- **Facts:** `market_snapshot`, `ev_monthly`, `forecast_monthly`, `forecast_summary`, `backtest_metrics`, `priority_scores`, `sensitivity_scenarios`, `forecast_uncertainty`.
- **Relationships:** `Country[area]` 1→* to 6 fact tables, and `Calendar[month]` 1→* to `ev_monthly` and `forecast_monthly`.
- **Main measures (DAX):**

| Measure | Meaning | Formula | Used on |
|---|---|---|---|
| `Pangsa EV 12 bln` | EV share, last 12 months | `DIVIDE([EV 12 bln], [Total mobil 12 bln])` | page 1 card |
| `Headroom 12 bln` | Non-EV cars sold, last 12 months | `SUM(market_snapshot[headroom_12m])` | page 1 |
| `Pangsa EV rolling 12 bln` | Rolling 12-month EV share | `AVERAGE(ev_monthly[ev_share_roll12])` | trend chart |
| `Forecast P10 / P50 / P90` | Forecast and 80% range | `SUM(forecast_monthly[p10 / p50 / p90])` | page 2 |
| `MAPE 1-12 bln` | Back-test error, months 1–12 | `CALCULATE(AVERAGE(backtest_metrics[mape]), backtest_metrics[horizon] = "1-12")` | page 2 |
| `Skor`, `Kontribusi …` | Score and contribution per criterion | `SUM(priority_scores[...])` | page 3 |
| `Peringkat 1 (prior seragam / terpusat)` | Share of rank 1 under the uniform / centred weight prior | `SUM(priority_scores[mc_share_rank1 / mc_centered_share_rank1])` | page 3 |
| `P(ID>TH) independen / guncangan bersama` | P(Indonesia > Thailand), independent errors / common shock | `CALCULATE(MAX(forecast_uncertainty[p_indonesia_beats_thailand]), forecast_uncertainty[correlation] = "...")` | page 3 |

All numbers are computed in Python/SQL. The dashboard only **displays** them, so it always matches the notebooks and the executive summary.

## 3. The three pages and the questions they answer

| Page | Visuals | Business question |
|---|---|---|
| **1. Market today** (`Kondisi pasar`) | 3 cards (EVs last 12m, EV share, headroom) · bar of EVs last 12m by country · bar of headroom by country · EV share trend line (rolling 12m, + World) · growth table · country slicer | P1, P5 |
| **2. Forecast** | actual EVs vs forecast P10/P50/P90 (one country at a time) · 12-month forecast table with 80% range · bar of MAPE, model vs 2 baselines · country slicer | P2 |
| **3. Score & recommendation** (`Skor & rekomendasi`) | stacked bar of score contributions · bar of rank-1 share under two priors · 2 P(ID>TH) cards · summary table per country (with adoption stage) · sensitivity scenario table | P3, P4 |

Every page shows **"Data: Ember (CC BY 4.0)"** and a note that the company is fictional.

![Page 1: market today](screenshots/01-market-today.png)
![Page 2: forecast](screenshots/02-forecast.png)
![Page 3: score and recommendation](screenshots/03-recommendation.png)

## 4. How to open

1. Open **Power BI Desktop**, then **File → Open → Browse** → select `dashboard\ev_expansion.pbip`.
   - If Power BI says the PBIP format is not enabled: **File → Options and settings → Options → Preview features**, tick **Power BI Project (.pbip) save option**, then restart.
2. Point the model to your copy of the data: **Home → Transform data → Edit parameters → DataFolder**,
   enter the full path to the project's `data\processed\` folder (ending with `\`), then **Apply changes**.
   The path stored in the file is the author's local folder, so this step is needed on any other machine.
3. PBIP does not store data, so the visuals are empty when the file is first opened. Click **Home → Refresh**.
4. Check the numbers on page 3. Indonesia's score should be **0.800** and Thailand's **0.758**. P(ID>TH) should be **50%** (independent errors) and **73%** (common shock). If not, the data has not been refreshed.
5. **Save with Ctrl+S** (stays in PBIP format). Do **not** "Save as .pbix" into the repository.

## 5. Taking the 3 screenshots

1. Maximise the Power BI Desktop window and collapse the right-hand panes (Filters / Visualizations / Data) with the small arrows on their edges, so the canvas fills the screen.
2. For each page:
   - **Page 1:** leave the slicer empty (all countries).
   - **Page 2:** select **Indonesia** in the slicer, so the P10/P50/P90 lines are readable.
   - **Page 3:** leave as is.
3. Press **Win + Shift + S**, select the report canvas, open the capture in Snipping Tool and **Save as PNG**:
   - `dashboard/screenshots/01-market-today.png`
   - `dashboard/screenshots/02-forecast.png`
   - `dashboard/screenshots/03-recommendation.png`
4. Alternative: **File → Export → Export to PDF**, then take the screenshots from the PDF.
5. Keep the same file names: the main README and this guide already show them.

## 6. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| "File not found" error on refresh | `DataFolder` points to another folder | Step 4.2 |
| Data type error in one table | Number format in the CSV changed | Transform data → select the table → check the `Typed` step; make sure the locale is `en-US` |
| One visual shows "Can't display the visual" | The visual configuration does not match your Power BI version | Delete that visual and rebuild it by hand: pick the visual type and drag the columns/measures listed in section 3 (all measures exist in the model) |
| Country order is random | Sort by column was lost | Select `Country[area]` → Column tools → **Sort by column** → `sort_order` |

## 7. Design choices

- **Why PBIP, not `.pbix`?** A `.pbix` is a binary file: it cannot be diffed or reviewed on GitHub, and it grows because it stores data. PBIP is plain text.
- **Why compute the numbers in Python, not DAX?** One source of truth. Re-computing the score in DAX would risk numbers that differ from the notebooks.
- **Why `Country` and `Calendar` tables?** It is a *star schema*: one country slicer and one time axis filter many fact tables at once.
