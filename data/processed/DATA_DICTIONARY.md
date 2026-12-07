# Data dictionary — `data/processed/`

Output tables for Power BI and the executive summary. All files are rebuilt by
`src/run_pipeline.py`. Conventions: snake_case columns, dates as `YYYY-MM-DD`
(first day of the month), **percentages stored as fractions** (0.27 = 27%).
Data: Ember Monthly EV Sales (CC BY 4.0), downloaded 2026-11-30.

| File | Grain | Produced by | Use |
|---|---|---|---|
| `ev_monthly_asean.csv` | area × month (ASEAN-5 + World, 2018+) | notebook 02 | trend pages |
| `market_snapshot.csv` | area (ASEAN-5) | notebook 02 | P1 + P5 cards/tables |
| `forecast_monthly.csv` | area × month (actual 2021+ and 24-month forecast) | notebook 03 | forecast line + band |
| `forecast_summary.csv` | area | notebook 03 | 12m / 24m forecast totals |
| `backtest_metrics.csv` | area × model × horizon band | notebook 03 | model accuracy page |
| `backtest_metrics_total12.csv` | area | notebook 03 | accuracy of 12-month totals + bias |
| `backtest_predictions.csv` | area × origin × horizon | notebook 03 | drill-down of the backtest |
| `clusters.csv` | country (54) | notebook 04 | adoption-stage scatter |
| `priority_scores.csv` | area (ASEAN-5) | notebook 05 | ranking page |
| `criteria_definitions.csv` | criterion | notebook 05 | legend / tooltip text |
| `sensitivity_scenarios.csv` | scenario | notebook 05 | robustness table |
| `breakeven_indonesia.csv` | scenario | notebook 05 | home-market break-even |
| `forecast_summary_v1.csv` | area | notebook 03 | same as `forecast_summary.csv` for the earlier model version v1 (comparison scenario) |
| `forecast_model_versions.csv` | area | notebook 03 | v1 vs v2 accuracy, bias, forecast and peak month |
| `forecast_uncertainty_scores.csv` | correlation assumption | notebook 05 | P(Indonesia > Thailand) and rank-1 shares when forecast uncertainty is propagated |
| `bias_correction_oos.csv` | area | notebook 05 | out-of-sample test of bias correction (early-origin bias applied to late origins) |

## Key columns

**ev_monthly_asean.csv**: `ev_registrations` (BEV+PHEV), `all_registrations` (all new cars),
`non_ev_registrations`, `ev_share` (monthly), `ev_yoy` (vs same month last year),
`ev_roll12` / `all_roll12` (rolling 12-month totals, only when 12 full months exist),
`ev_share_roll12`.

**market_snapshot.csv**: `latest_month` (differs by country), `ev_registrations_12m`,
`all_registrations_12m`, `ev_share_12m`, `ev_growth_12m` (last 12m vs previous 12m),
`ev_yoy_avg_6m` / `ev_yoy_std_6m` (level and volatility of monthly YoY, last 6 months),
`headroom_12m` (= all − EV), `share_of_asean_headroom`, `rank_*`.

**forecast_monthly.csv**: `series` = `actual` or `forecast`; `h` = months ahead;
`p10` / `p50` / `p90` = calibrated 80% range and median forecast of monthly EV registrations.

**forecast_summary.csv**: `f12_*` = sum of the next 12 forecast months; `f13_24_*` = months 13–24;
`f12_growth` = f12_p50 / actual last 12m − 1; `f12_rel_width` = (p90 − p10) / p50 (risk criterion);
`f24_cagr` = annualised growth over 2 years; `interval_scale_c` = calibration factor applied to the range;
`implied_share_f12_if_market_flat` = sanity check (forecast EV / current total market).

**backtest_metrics.csv**: `model` ∈ {`global_xgboost`, `seasonal_naive`, `naive_last`},
`horizon` ∈ {`1-12`, `13-24`}, `mape` (fraction), `mae`, `rmse` (units), `n_forecasts`,
coverage of the 80% range before/after calibration.

**clusters.csv**: features (`ev_share_12m`, `share_gain_24m`, `ev_cagr_2y`, `volatility_24m`),
`stage` (Indonesian label), `stage_en` ∈ {`early`, `surging`, `mature`}, `stage_score` (1.0 / 0.5 / 0.0),
`pc1` / `pc2` (PCA coordinates for the scatter), `bootstrap_label_stability` (ASEAN only).

**priority_scores.csv**: `raw_*` (criterion values), `norm_*` (0–1 after normalisation),
`contrib_*` (weighted contribution), `score` / `rank` (base weights), `score_equal` / `rank_equal`
(20% each), `mc_*` (10,000 weight sets, uniform Dirichlet prior), `mc_centered_*` (10,000 weight sets,
Dirichlet centred on the base weights × 20), `stage_score_expected` (bootstrap-weighted stage score),
`breakeven_bonus_indonesia_base` (negative = Indonesia already first), `indonesia_ev_margin_before_losing_rank1`,
`breakeven_ev_equivalent_indonesia_model_v1`.

**clusters.csv** (extra columns): `boot_share_early` / `boot_share_surging` / `boot_share_mature` (share of
bootstrap runs per label, ASEAN only), `stage_score_expected`.

**forecast_uncertainty_scores.csv**: `correlation` ∈ {`independent`, `common_shock`},
`p_indonesia_beats_thailand`, `share_rank1_<country>`.

All forecast tables use **model v2** (seasonal index averaged over up to 3 years) unless the file name ends in `_v1`.
