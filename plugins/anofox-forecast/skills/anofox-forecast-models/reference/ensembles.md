# Ensembles

Combine several models per series. Combination methods: `'mean'` (default), `'median'`, `'weighted_mse'`, `'inverse_aic'`, `'stacking'`, `'horizon_adaptive'`.

```sql
CREATE OR REPLACE TABLE ae_test AS
SELECT 1 AS id, DATE '2020-01-01' + INTERVAL (i - 1) DAY AS ds, 10.0 + i * 0.5 AS y
FROM range(1, 61) t(i);
```

## Automatic: method `'AutoEnsemble'`

Fits `AutoARIMA`, `AutoETS` and `AutoTheta`, ranks them by in-sample MSE and combines the best `top_k` (default 3). Params: `top_k`, `combination_method`, `seasonal_period`. Intervals are the ensemble's own at `confidence_level`.

```sql
SELECT forecast_step, yhat, yhat_lower, yhat_upper, model_name
FROM ts_forecast_by('ae_test', id, ds, y, 'AutoEnsemble', 5, '1d',
    {top_k: 2, combination_method: 'median', seasonal_period: 0});
```

`ts_cv_forecast_by(..., 'AutoEnsemble', ...)` backtests it with default `top_k` / `combination_method` only; its params do not reach the ensemble. For other settings, backtest fold by fold (`examples/forecasting/ensemble_intervals.sql`).

## Chosen members: `ts_forecast_ensemble_by`

```text
ts_forecast_ensemble_by(source, group_col, date_col, target_col, members VARCHAR[], horizon, frequency,
                        combination_method := 'mean', seasonal_period := 0)
  → group_col, forecast_step, date_col, yhat, yhat_lower, yhat_upper, model_name, level
```

Any model except `GARCH` and `AutoEnsemble` may be a member; at least 2. An unknown or blocked member is an error naming it.

```sql
SELECT * FROM ts_forecast_ensemble_by('ae_test', id, ds, y, ['AutoARIMA', 'AutoETS', 'Theta'], 5, '1d',
    combination_method := 'weighted_mse');
```

## Member weights

```sql
-- chosen members: one row per series and member
SELECT * FROM ts_ensemble_inspect_by('ae_test', id, ds, y, ['AutoARIMA', 'AutoETS', 'Theta'],
    combination_method := 'weighted_mse')
ORDER BY id, member_name;

-- AutoEnsemble: member_name, weight, score (in-sample MSE), rank
SELECT * FROM ts_auto_ensemble_inspect_by('ae_test', id, ds, y, top_k := 3, combination_method := 'mean')
ORDER BY id, rank;
```

`ts_auto_ensemble_inspect_by` returns `weight` only for `'mean'` (= 1/k); for other methods `weight` is `NULL` (not exposed by the crate), `score` is always filled.
