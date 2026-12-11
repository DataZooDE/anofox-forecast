---
name: anofox-forecast-models
description: >
  Forecast time series in DuckDB with the anofox_forecast extension
  (ts_forecast_by and its siblings). Use to forecast many series at once,
  pick one of the 36 models, add exogenous regressors (promotions, weather),
  pool short series in a panel model, forecast several variables jointly
  (VAR), build an ensemble, fix model parameters, or explain a fitted model.
version: 2026.11.26
user-invocable: false
---

# anofox_forecast — models and forecasts

**Extension:** `anofox_forecast` v2026.11.26 (Rust crate `anofox-forecast` v0.23.0) | **DuckDB:** v2.0.0 / v1.5.6 | every `ts_*` name also exists as `anofox_fcst_ts_*`

A model is a method string (`'AutoETS'`, `'Theta'`, …) passed to a table macro that fits one model per series and returns `horizon` rows per series. A typical job: prepare the data (data-prep skill) → detect the seasonal period (detection skill) → forecast → backtest the choice (backtest skill). It is done when every series has its forecast rows and the model choice is backed by a backtest score.

## Forecast many series

```text
ts_forecast_by(source, group_col, date_col, target_col, method, horizon, frequency [, params])
  → group_col, forecast_step, ds, yhat, yhat_lower, yhat_upper, model_name, level
```

- `source` is a table name as a string; the columns are unquoted. `group_col` may be an expression (`store || '-' || region`); the output column is then named after it, so in later steps on the result pass that column by its quoted name (`"((store || '-') || region)"`), not the expression. Materialise a CTE into a table first.
- `frequency` (`'1d'`, `'1h'`, `'1w'`, `'1mo'`, `'1q'`, `'1y'`, or `'1 day'`) has no default.
- Method names are case-sensitive: `'AutoETS'` works, `'autoets'` is an error.
- `params` is a STRUCT (`{seasonal_period: 7}`, keeps numbers typed) or a MAP of strings (`MAP{'seasonal_period': '7'}`). Never mix numbers and strings in one MAP: `MAP{'seasonal_period': 7, 'model': 'AAA'}` fails; use the STRUCT. An unknown key is an error.
- The output keeps the group column's name, names the date column `ds` whatever its input name, and puts the forecast in `yhat`. `level` is the interval coverage (`confidence_level`, default `0.9`), `NULL` without an interval, so two levels stack with `UNION ALL`.

```sql
SELECT * FROM ts_forecast_by('sales', product_id, ds, y, 'AutoETS', 14, '1d', {seasonal_period: 7});
```

**Seasonal period.** Without `seasonal_period` / `seasonal_periods` every forecast surface detects a period itself. Models that can run without a season (`ETS`, `AutoETS`, `ARIMA`, `AutoARIMA`, Theta family, `MFLES`) then fall back to non-seasonal; models that need one (`SeasonalNaive`, `SeasonalWindowAverage`, `HoltWinters`, `SeasonalES`, `SeasonalESOptimized`, `MSTL`, `AutoMSTL`, `TBATS`, `AutoTBATS`) raise an error naming the model. Detect the period with `ts_detect_periods_by` and pass it explicitly for reproducible results.

```sql
-- detect, then forecast with the panel's most common period
CREATE OR REPLACE TABLE periods AS
SELECT product_id, ROUND(primary_period)::INTEGER AS sp FROM ts_detect_periods_by('clean', product_id, ds, y, MAP{});

CREATE OR REPLACE TABLE forecasts AS
SELECT * FROM ts_forecast_by('clean', product_id, ds, y, 'AutoETS', 14, '1d',
    {seasonal_period: (SELECT mode() WITHIN GROUP (ORDER BY sp) FROM periods)::INTEGER});
```

## Pick a model

| Data | First try | Alternative |
|---|---|---|
| Don't know | `AutoETS` | `Laplace` |
| Trend, no season | `AutoETS` | `Theta` |
| One season (weekly, monthly) | `AutoETS` with `seasonal_period` | `AutoTheta`, `Laplace` |
| Monthly retail counts | `Laplace` with `laplace_variant: 'auto_aid'` | `AutoTheta` |
| Several seasons (hourly: 24 + 168) | `MSTL` | `MFLES`, `TBATS` |
| Intermittent (many zeros) | `CrostonSBA` | `Laplace` with `'auto_aid'` |
| Thousands of series, speed matters | `Laplace` | `SeasonalES` |
| Under ~20 observations | `Naive` | `SES`; or a panel model |
| Volatility of returns | `GARCH` (`yhat` is σ, not σ²) | — |

`Holt`, `HoltWinters`, `SES` and `SeasonalES` use fixed smoothing constants: fast baselines, but their intervals can be far too wide (HoltWinters: 40× AutoETS on a weekly test series). Prefer the estimated models (`Auto*`, `*Optimized`) unless you give the parameters.

All 36 models:

| Family | Models |
|---|---|
| Automatic | `AutoETS`, `AutoARIMA`, `AutoTheta`, `AutoMFLES`, `AutoMSTL`, `AutoTBATS` |
| Baseline | `Naive`, `SMA` (`window`, default 5), `SeasonalNaive`, `SeasonalWindowAverage`, `SES` (fixed α), `SESOptimized`, `RandomWalkDrift` |
| Exponential smoothing | `Holt`, `HoltWinters`, `SeasonalES` (fixed smoothing), `SeasonalESOptimized` |
| Theta | `Theta`, `OptimizedTheta`, `DynamicTheta`, `DynamicOptimizedTheta` |
| State space / ARIMA | `ETS` (`model: 'AAA'` etc.), `ARIMA` (requires `arima_order: [p,d,q]`), `Kalman` |
| Multi-seasonal | `MFLES`, `MSTL`, `TBATS` (`seasonal_periods: [24, 168]`) |
| Intermittent | `CrostonClassic`, `CrostonOptimized`, `CrostonSBA`, `ADIDA`, `IMAPA`, `TSB` |
| Other | `Laplace` (distributional mixture), `GARCH` (volatility) |

Per-model parameters, `Laplace` variants, `GARCH`, `Kalman`, `ARIMA` orders, fixed (given) parameters and the `AutoARIMA` time budget: [reference/models.md](reference/models.md).

**Intervals.** `yhat_lower` / `yhat_upper` are each model's own prediction interval at `confidence_level`. Panel models and `VAR` return no interval, nor do `MSTL` / `AutoMSTL` with regressors. For calibrated, distribution-free intervals use conformal prediction (backtest skill).

## Other forecasting tasks

| Task | Function | Details |
|---|---|---|
| One series, result as arrays | `ts_forecast(source, date_col, target_col, method, horizon, params)` | [reference/surfaces.md](reference/surfaces.md) |
| Inside `GROUP BY` or a window | `ts_forecast_agg(ds, y, method, horizon, params)` | [reference/surfaces.md](reference/surfaces.md) |
| Known future drivers (promo, price, weather) | `ts_forecast_exog_by` | [reference/exog.md](reference/exog.md) |
| Many short, similar series pooled | `ts_forecast_panel_by` (`GlobalETS`, `GlobalTheta`, `GlobalCroston`) | [reference/panel-var.md](reference/panel-var.md) |
| Several variables that drive each other | `ts_forecast_var_by` | [reference/panel-var.md](reference/panel-var.md) |
| Combine models | `'AutoEnsemble'` method, `ts_forecast_ensemble_by`, member weights | [reference/ensembles.md](reference/ensembles.md) |
| Fitted parameters, components, in-sample fit | `ts_forecast_inspect_by`, `ts_forecast_explain_by`, `ts_forecast_fitted_by` | [reference/explain.md](reference/explain.md) |

Settings shared by several calls can live in variables: `SET VARIABLE horizon = 14;` then `getvariable('horizon')` in any argument (`$horizon` on DuckDB 2.0).
