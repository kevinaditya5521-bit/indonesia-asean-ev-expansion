# reports/review — validation scripts

Checks that the published numbers and conclusions hold. They read the current pipeline outputs
in `data/processed/`, so run `src/run_pipeline.py` first.

| File | What it checks |
|---|---|
| `review_checks.py` | Re-computes the key numbers from the raw Ember CSV with plain pandas (no SQL views, no `src/` modules): 12-month market figures against Ember's own share column, the priority score, the Monte Carlo weight test, Indonesia's margin before losing rank 1, and the back-test errors |
| `rv_leak.py` | Look-ahead test: corrupts all data after a back-test origin and checks that the training set and the predictions are unchanged. Needs the database from `src/load_data.py` |
| `rv_claims.py` | Stress-tests the conclusions: bias correction, naive forecasts, fragile stage labels, two weight priors, forecast uncertainty propagated into the score |
| `rv_spike.py` | Effect of one-off monthly spikes (e.g. Thailand, January 2026) on the forecast and the score |

Run from the project root:

```powershell
.venv\Scripts\python reports\review\review_checks.py
```
```powershell
.venv\Scripts\python reports\review\rv_leak.py
```
```powershell
.venv\Scripts\python reports\review\rv_claims.py
```
```powershell
.venv\Scripts\python reports\review\rv_spike.py
```

## What to expect

- **Market numbers** match the README and Ember's own rolling 12-month share (e.g. Indonesia 183,096 EVs, 27.39%).
- **Scores:** Indonesia 0.800, Thailand 0.758, Malaysia 0.624, Viet Nam 0.516, Singapore 0.327.
- **Margin:** Indonesia stays first unless its 12-month forecast falls by more than about 6,700 EVs (2.6%). The script prints `match` when its own brute-force search agrees with the pipeline.
- **No look-ahead:** 1,064 post-origin rows are corrupted and the max difference in P50 predictions is 0.
- **Stress tests:** Indonesia stays first in most scenarios. Thailand wins only with a naive "12 × last month" forecast for every country, or if Indonesia's stage label drops to "early".
- **Spikes:** smoothing each country's forecast peak month keeps the order (Indonesia 0.800, Thailand 0.710).
