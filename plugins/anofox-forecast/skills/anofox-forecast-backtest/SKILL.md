---
name: anofox-forecast-backtest
description: >
  Backtest and evaluate forecasts in DuckDB with the anofox_forecast
  extension. Use to cross-validate a model over time, compare models,
  compute accuracy metrics (MAE, RMSE, MAPE, MASE, coverage), or add
  calibrated prediction intervals by conformal prediction or bootstrap.
version: 2026.11.26
user-invocable: false
---

# anofox_forecast — backtesting, metrics, intervals

**Extension:** `anofox_forecast` v2026.11.26 (Rust crate `anofox-forecast` v0.23.0) | **DuckDB:** v2.0.0 / v1.5.6 | every `ts_*` name also exists as `anofox_fcst_ts_*`

A typical job: make folds from cleaned data → forecast every fold with each candidate model → score them per series → forecast with the winner → calibrate its intervals on the backtest residuals. It is done when the chosen model has a held-out score next to a simple baseline (`Naive` / `SeasonalNaive`).

## Cross-validate in two steps

```sql
-- daily_sales(product_id, date, quantity), gap-filled and imputed (data-prep skill)
-- 1. folds: 3 folds, 12 steps each
CREATE OR REPLACE TABLE cv_folds AS
SELECT * FROM ts_cv_folds_by('daily_sales', product_id, date, quantity, 3, 12, MAP{});

-- 2. fit on each fold's train rows, forecast its test rows
CREATE OR REPLACE TABLE cv_ets AS
SELECT * FROM ts_cv_forecast_by('cv_folds', product_id, date, quantity, 'AutoETS', {seasonal_period: 7});

-- 3. score per series and fold: the target is now y, the date keeps its name
SELECT product_id, fold_id,
       ts_mae(LIST(y ORDER BY date), LIST(yhat ORDER BY date)) AS mae,
       ts_rmse(LIST(y ORDER BY date), LIST(yhat ORDER BY date)) AS rmse
FROM cv_ets GROUP BY product_id, fold_id ORDER BY product_id, fold_id;
```

- `ts_cv_folds_by(source, group_col, date_col, target_col, n_folds, horizon, params)` → `<group_col>, <date_col>, <target_col>, fold_id, split` (`'train'` / `'test'`). Params: `window_type` (`'expanding'` default, `'fixed'`, `'sliding'`), `gap`, `embargo`, `initial_train_size`, `skip_length`, `min_train_size`, `clip_horizon` ([reference/cv.md](reference/cv.md)).
- Choose `horizon` equal to the production forecast horizon, and `n_folds` so the test windows cover the seasons that matter.
- `ts_cv_forecast_by(folds_table, group_col, date_col, target_col, method, params)` → `fold_id, <group_col>, <date_col>, y, split, yhat, yhat_lower, yhat_upper, model_name, level`, test rows only. **The target column is renamed `y`; the date column keeps its name** (unlike `ts_forecast_by`, which renames the date to `ds`). Any model and params of `ts_forecast_by` work (models skill). Passing the raw table instead of folds is an error.
- Other columns (promotions, prices) are not carried into the folds: join them back with `ts_cv_hydrate_by`. Rolling-origin forecasts, custom cut-offs, leakage check, memory estimate: [reference/cv.md](reference/cv.md).

## Compare models

```sql
CREATE OR REPLACE TABLE cv_naive AS
SELECT * FROM ts_cv_forecast_by('cv_folds', product_id, date, quantity, 'SeasonalNaive', {seasonal_period: 7});

SELECT model_name, avg(mae) AS mae FROM (
    SELECT model_name, product_id, fold_id, ts_mae(LIST(y ORDER BY date), LIST(yhat ORDER BY date)) AS mae
    FROM (SELECT * FROM cv_ets UNION ALL SELECT * FROM cv_naive)
    GROUP BY ALL)
GROUP BY model_name ORDER BY mae;
```

`model_name` can differ between series for automatic models (it names the chosen spec); add a label column per run when you need one row per candidate.

## Metrics

Call the array functions under `GROUP BY`, always with `ORDER BY` inside `LIST(...)`:

| Function | Notes |
|---|---|
| `ts_mae`, `ts_mse`, `ts_rmse`, `ts_bias`, `ts_r2`, `ts_smape` | `(actual[], forecast[])` |
| `ts_mape(actual[], forecast[])` | `NULL` if any actual is 0: use `ts_smape` or `ts_mase` for intermittent data |
| `ts_mase(actual[], forecast[], insample[], seasonal_period)` | scaled by the in-sample seasonal naive error; all 4 arguments required |
| `ts_rmae(actual[], pred1[], pred2[])` | relative MAE, < 1 → pred1 better |
| `ts_coverage(actual[], lower[], upper[])` | share inside the interval |
| `ts_quantile_loss(actual[], forecast[], q)`, `ts_mqloss` | quantile forecasts |

A position where any input is `NULL` is skipped; no complete position gives `NULL`. The `ts_*_by` metric macros (`ts_mae_by`, …) are deprecated and far slower. `ts_metrics_by` returns several metrics as rows. MASE with history rows and details: [reference/metrics.md](reference/metrics.md).

## Calibrated intervals (conformal)

```sql
-- calibrate on backtest residuals (one row per series), apply to a new forecast
CREATE OR REPLACE TABLE calib AS
SELECT * FROM ts_conformal_calibrate('cv_ets', product_id, y, yhat, params := {'alpha': 0.1});

CREATE OR REPLACE TABLE fc AS
SELECT * FROM ts_forecast_by('daily_sales', product_id, date, quantity, 'AutoETS', 12, '1d', {seasonal_period: 7});

-- ts_forecast_by names the date column ds, so apply on ds;
-- the result names its key columns literally group_col and date_col
SELECT group_col AS product_id, date_col AS ds, yhat, yhat_lower, yhat_upper, level
FROM ts_conformal_apply_by('fc', product_id, ds, yhat, 'calib')
ORDER BY product_id, ds;
```

Column names after each step: `ts_cv_forecast_by` → `<date_col>`, `y`, `yhat`; `ts_forecast_by` → `ds`, `yhat`; `ts_conformal_calibrate` / `ts_conformal_apply_by` / `ts_conformal_by` → literally `group_col`, `date_col` (rename them back).

- `alpha` is the miss rate: 0.1 → 90 % intervals. Coverage holds when residuals are exchangeable and the calibration set is large enough (≥ 9 residuals per series for `alpha` 0.1 symmetric, 19 asymmetric); below that the result has `calibration_insufficient = true` and `NULL` bounds.
- Calibrate on residuals of the same model and horizon you forecast with. Use more folds for more residuals, or `params := {'alpha': 0.1, 'pooled': true}` to pool all series.
- Check the result in a later backtest with `ts_coverage`.
- One-step `ts_conformal_by`, asymmetric / adaptive methods, array helpers, bootstrap intervals: [reference/intervals.md](reference/intervals.md).
