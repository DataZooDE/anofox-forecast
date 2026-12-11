# Inspect and explain a model

## `ts_forecast_inspect_by` — fitted parameters

```text
ts_forecast_inspect_by(source, group_col, date_col, target_col, method [, params]) → group_col, inspection STRUCT
```

`(inspection).model_family` says which fields are filled; the others are `NULL`. `raw_json` has everything.

| `model_family` | Fields |
|---|---|
| `Ets` | `spec`, `alpha`, `beta`, `gamma`, `phi`, `trend_component`, `seasonal_component`, `residuals` |
| `Arima` | `order_p`, `order_d`, `order_q`, `seasonal_order_P` / `_D` / `_Q` / `_s`, `coefficients`, `aic`, `bic` |
| `Theta` | `variant`, `theta`, `alpha` |
| `Tbats` | `seasonal_periods`, `box_cox_lambda`, `selected_config`, `aic` |
| `Mfles` | `max_rounds`, `multiplicative`, `penalty`, `trend_component`, `seasonal_component` |
| `Mstl` | `seasonal_periods`, `iterations`, `trend_component`, `seasonal_component` |
| `Laplace` | `leaf_names`, `leaf_weights`, `horizon_dists_json` |

Models: `ETS` (with `model`), `AutoETS`, `AutoARIMA`, `AutoTheta`, `AutoTBATS`, `MFLES`, `AutoMFLES`, `MSTL`, `AutoMSTL`, `Laplace`; others raise `does not implement Inspectable`.

```sql
SELECT product_id, (inspection).spec, (inspection).alpha, (inspection).beta, (inspection).gamma
FROM ts_forecast_inspect_by('sales', product_id, ds, y, 'AutoETS', {seasonal_period: 7});
```

## `ts_forecast_explain_by` — forecast components

```text
ts_forecast_explain_by(source, group_col, date_col, target_col, method, horizon [, params])
  → group_col, decomposition STRUCT(horizon, level[], trend[], seasonal[], residual[], named_components_json, raw_json)
```

Each array has `horizon` entries; `level + trend + seasonal + named + residual = yhat`. Models: `ETS` (with `model`), `MSTL`, `AutoMSTL`, `Theta`; others raise `does not implement Explainable`.

```sql
SELECT product_id, (decomposition).level, (decomposition).trend, (decomposition).seasonal
FROM ts_forecast_explain_by('sales', product_id, ds, y, 'ETS', 12, {model: 'AAA', seasonal_period: 7});
```

Long form for plotting, joinable to `ts_forecast_by` on group, `forecast_step` and date:
`ts_forecast_explain_long_by(source, group_col, date_col, target_col, method, horizon, frequency, params := MAP{})` → `<group_col>, forecast_step, <date_col>, component, value`.

## `ts_forecast_fitted_by` — in-sample fit and residuals

`ts_forecast_fitted_by(source, group_col, date_col, target_col, method, params := MAP{})` → one row per source row: `<group_col>, <date_col>, <target_col>, fitted, residual, model_name`. Feed `residual` to the residual tests (eda skill).

```sql
SELECT * FROM ts_forecast_fitted_by('sales', product_id, ds, y, 'AutoETS', params := {seasonal_period: 7})
LIMIT 5;
```
