# Results in this repository

Summary tables only. The 200 per-run JSON records, the 2,160 calibration runs and the 225
forecaster history runs live in the shared Drive evidence folder, because they are bulky and
regenerable from the frozen seeds with `./run_all.sh`.

| File | Contents |
|---|---|
| `final_means.csv` | Mean and 95% CI half-width per scenario, method and metric |
| `final_summary.json` | The same, plus paired comparisons with percentage change and p-values |
| `all_runs.csv` | One row per evaluation run (200 rows) |
| `summary.json` | Mean and SD per scenario and method |
| `calib_B3.json`, `calib_P.json` | All 27 calibration candidates per method, with the frozen winner |
| `forecast_results.json` | LSTM vs GRU selection, test errors, baseline comparisons |
| `model_bakeoff.json`, `model_bakeoff2.json` | Supplementary benchmark of nine forecasters |
