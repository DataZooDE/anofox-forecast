# Conformal and bootstrap intervals

| Approach | Functions | When |
|---|---|---|
| One step | `ts_conformal_by` | backtest results in hand, intervals on those rows now |
| Calibrate once, apply often | `ts_conformal_calibrate` → `ts_conformal_apply_by` | production: calibrate on a backtest, apply to each new forecast |
| Arrays | `ts_conformal_predict`, `ts_conformal_quantile`, … | custom pipelines over `LIST(residual)` |
| Bootstrap | `ts_bootstrap_intervals`, `ts_bootstrap_quantiles` | resampled residual paths, any quantiles |

## Params

| Key | Default | Meaning |
|---|---|---|
| `alpha` | 0.1 | miss rate (0.1 → 90 %, 0.05 → 95 %) |
| `method` | `'symmetric'` | `'symmetric'` (`'split'`), `'asymmetric'` (skewed residuals), `'adaptive'` (needs `difficulty_col`) |
| `pooled` | false | `ts_conformal_calibrate`: one calibration over all series instead of one per series |

Minimum calibration size: 9 residuals for `alpha` 0.1 symmetric, 19 asymmetric. Below it: `calibration_insufficient = true`, `NULL` bounds, never a silently clamped quantile. The output `coverage` is the empirical share of calibration residuals covered; `nominal_level` is the requested level.

## `ts_conformal_calibrate` / `ts_conformal_apply_by`

`ts_conformal_calibrate(backtest_table, group_col, actual_col, forecast_col, params := …)` → one calibration row per group (or one pooled row with a `NULL` key): `<group_col>, method, conformity_score, coverage, nominal_level, n_calibration, calibration_insufficient`.
`ts_conformal_apply_by(forecast_table, group_col, date_col, forecast_col, calibration_table)` — the last argument is the calibration table's name. Each group uses its own row, else a pooled row if present. The calibration table's key is its first column, whatever its name. Output: `<group_col>, <date_col>, point, lower, upper, method, conformity_score, yhat, yhat_lower, yhat_upper, level` (= 1 − alpha), key and date under the input names.

## `ts_conformal_by`

`ts_conformal_by(backtest_results, group_col, date_col, actual_col, forecast_col, point_forecast_col, params := MAP{}, difficulty_col := NULL)` → one row per group and date: `<group_col>`, `<date_col>` (input names), `point`, `lower`, `upper`, then `yhat`, `yhat_lower`, `yhat_upper`, `level`. Rows are paired by date, never by sorting values.

```sql
SELECT * FROM ts_conformal_by('backtest', product_id, date, actual, forecast, forecast, params := {'alpha': 0.1});
```

## Array helpers

`ts_conformal_predict`, `ts_conformal_predict_asymmetric`, `ts_conformal_predict_per_step`, `ts_conformal_quantile`, `ts_conformal_intervals`, `ts_conformal_learn` / `ts_conformal_apply` (strategies `'split'`, `'crossval'`), `ts_conformal_coverage`, `ts_conformal_evaluate`.

`NULL` / `NaN` residuals are dropped from the pool; forecast positions keep their place (`NULL` in → `NULL` out). `ts_conformal_predict_per_step` errors unless the residual count is a multiple of `horizon` and the forecast has `horizon` entries (`try(...)` turns it into `NULL`).

## Bootstrap

```text
ts_bootstrap_intervals(residuals[], forecasts[], n_paths, coverage, seed) → STRUCT(point[], lower[], upper[], coverage)
ts_bootstrap_quantiles(residuals[], forecasts[], n_paths, quantiles[], seed) → STRUCT(point[], quantiles[], "values"[])
```

`n_paths` ≥ 10 and `n_paths × len(forecasts)` ≤ 10 million; `coverage` in (0, 1). Skewed residuals put the long tail on the correct side. `values` is flat: one block of `len(forecasts)` values per quantile.

```sql
SELECT ts_bootstrap_intervals([0.2, -0.3, 0.1, -0.2, 0.15, -0.1, 0.05, -0.05],
                              [10.0, 11, 10.5, 12, 11.5, 13, 12.5, 14], 1000, 0.90, 42) AS r;
```
