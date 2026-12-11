# Metrics details

## MASE

`ts_mase(actual[], forecast[], insample[], seasonal_period)` = MAE(actual, forecast) / mean(|insample_t − insample_{t−seasonal_period}|) (Hyndman-Koehler). `insample` is the training history; lag pairs touching a missing value are skipped; a zero scale gives `NULL`. The old 3-argument form (a relative MAE) is removed: use `ts_rmae`.

Per fold, the history is that fold's train rows:

```sql
CREATE OR REPLACE TABLE f AS SELECT * FROM ts_cv_folds_by('clean', product_id, ds, y, 2, 7, MAP{});
CREATE OR REPLACE TABLE fc AS SELECT * FROM ts_cv_forecast_by('f', product_id, ds, y, 'Naive', MAP{});
```

```sql
SELECT fc.product_id, fc.fold_id,
       ts_mase(LIST(fc.y ORDER BY fc.ds), LIST(fc.yhat ORDER BY fc.ds),
               (SELECT LIST(t.y ORDER BY t.ds) FROM f t
                WHERE t.product_id = fc.product_id AND t.fold_id = fc.fold_id AND t.split = 'train'),
               7) AS mase
FROM fc GROUP BY fc.product_id, fc.fold_id;
```

## Several metrics as rows: `ts_metrics_by`

`ts_metrics_by(source, date_col, actual_col, forecast_col, metrics := ['mae','mse','rmse','mape','smape','r2','bias'], seasonal_period := 1)` → `<key columns>, metric, value`. `source` is a subquery; every column besides the three named ones is a key (keep `model_name` in to compare models). `'mase'` needs history rows with a `NULL` forecast dated before the first forecast.

```sql
SELECT * FROM ts_metrics_by(
    (SELECT product_id, model_name, ds, y, yhat FROM fc),
    'ds', 'y', 'yhat', metrics := ['mae', 'rmse']);
```

## Deprecated macros

`ts_mae_by`, `ts_rmse_by`, `ts_mse_by`, `ts_mape_by`, `ts_smape_by`, `ts_bias_by`, `ts_mase_by`, `ts_rmae_by`, `ts_r2_by`, `ts_coverage_by`, `ts_quantile_loss_by`, `ts_interval_width_by` still work but are ~2400× slower and serial; use the array function under `GROUP BY`. Interval width: `ts_mean_interval_width(lower[], upper[])`.
