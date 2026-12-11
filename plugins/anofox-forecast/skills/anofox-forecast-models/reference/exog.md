# Exogenous regressors

Use when future values of the drivers are known for every forecast step (planned promotions, prices, calendar flags, a weather forecast). A driver only observed later needs its own forecast first.

Models that take regressors: `Naive`, `ARIMA` (still needs `arima_order`), `AutoARIMA`, `Theta`, `OptimizedTheta`, `DynamicTheta`, `DynamicOptimizedTheta`, `AutoTheta`, `ETS`, `AutoETS`, `MFLES`, `MSTL`. Any other model with a regressor is an error listing these.

- The future table holds the regressor columns for exactly `horizon` rows per series, one per step.
- `model_name` is the base model's name with ` with regressors` appended, e.g. `AutoARIMA(3,1,0)(1,0,0)[5] with regressors`.
- A regressor that is constant over the history (a holiday flag never 1 in training) is dropped before fitting; `model_name` then has no ` with regressors`.
- `MSTL` / `AutoMSTL` with regressors return no interval.

## `ts_forecast_exog_by` — many series

```text
ts_forecast_exog_by(source, group_col, date_col, target_col, xreg_cols VARCHAR[],
                    future_source, future_date_col, future_xreg_cols VARCHAR[],
                    frequency, method, horizon, params)
  → id, forecast_step, date, yhat, yhat_lower, yhat_upper, model_name, ds, level
```

Note the order: `frequency` comes before `method` and `horizon` here. Unlike `ts_forecast_by`, the output names the group column `id`; `date` and `ds` both hold the forecast timestamp (`TIMESTAMP`).

```sql
CREATE OR REPLACE TABLE hist AS
SELECT 'A' AS id, DATE '2024-01-01' + INTERVAL (g) DAY AS d,
       10 + g * 0.5 + 3 * sin(g) AS y, 20.0 + g * 0.1 AS temp
FROM range(0, 40) t(g);
CREATE OR REPLACE TABLE fut AS
SELECT 'A' AS id, DATE '2024-01-01' + INTERVAL (40 + g) DAY AS d, 24.0 + g * 0.1 AS temp
FROM range(0, 7) t(g);

SELECT * FROM ts_forecast_exog_by('hist', id, d, y, ['temp'], 'fut', d, ['temp'], '1d', 'AutoARIMA', 7, MAP{});
```

## `ts_forecast_exog` — one series

Without `group_col` and `frequency`; returns one row of arrays (`point_forecasts`, `lower_bounds`, `upper_bounds`, `model_name`, `aic`, `bic`, `mse`).

```sql
SELECT * FROM ts_forecast_exog('hist', d, y, ['temp'], 'fut', d, ['temp'], 'AutoARIMA', 7, MAP{});
```
