# Model parameters

Keys go in the `params` STRUCT / MAP of `ts_forecast_by`, `ts_cv_forecast_by`, `ts_forecast`, `ts_forecast_agg`. A key a model does not use is an error naming it.

## Keys every model accepts

| Key | Type | Notes |
|---|---|---|
| `seasonal_period` | INTEGER | 7 weekly on daily data, 12 monthly, 24 hourly; omitted → detected |
| `seasonal_periods` | INTEGER[] | multi-seasonal models: `[24, 168]` in a STRUCT, `'[24, 168]'` in a MAP |
| `confidence_level` | DOUBLE | interval coverage in (0, 1), default 0.90 |

## Per model

| Model | Keys | Notes |
|---|---|---|
| `AutoETS` | `model_pool` (`'complete'` default, `'reduced'`) | a failed fit is an error, never a silent substitute |
| `ETS` | `model` (`'AAA'`, `'MAM'`, `'AAdN'`, …) | without `model` runs the AutoETS selection and reports the chosen spec, e.g. `ETS(A,A,M)` |
| `AutoARIMA` | `max_models` (default 94), `time_budget_ms` | see "AutoARIMA fit cost" |
| `ARIMA` | `arima_order` `[p,d,q]` (required), `seasonal_order` `[P,D,Q]` + `seasonal_period` | bare `p`/`d`/`q` keys are rejected; `model_name` reports the order and adds ` with drift` / ` with non-zero mean` when an intercept is kept |
| `SMA`, `SeasonalWindowAverage` | `window` (default 5) | |
| `Kalman` | `kalman_model`: `'local_level'` (default, flat forecast) or `'local_linear_trend'` | fixed variances, not estimated |
| `GARCH` | `garch_p`, `garch_q` (default 1, 1) | see below |
| `MFLES`, `MSTL`, `TBATS`, `Auto*` of them | `seasonal_periods` | `AutoMFLES` / `AutoMSTL` are aliases of `MFLES` / `MSTL` (same `model_name`); `iterations`, `stl_method`, Box-Cox are not settable |
| `Laplace` | `laplace_variant`, `laplace_seasonal_batch_init` | see below |
| `Theta`, `DynamicTheta`, `Holt`, `HoltWinters`, `SES`, `SeasonalES`, `TSB` | — | fixed coefficients; use the `Optimized` variant to estimate them, or give them (next section) |

`SES` uses a fixed α = 0.3; `SESOptimized` estimates α (this is R's `ses()`).

## Forecast with given parameters

To forecast with parameters chosen elsewhere (a hyper-model, last month's fit):

- `ETS` with a `model` spec takes `alpha`, `beta`, `gamma`, `phi`; only the initial states are estimated.
- `TSB` takes `alpha_d`, `alpha_p`.
- `ARIMA` with `arima_order` takes `ar_coefficients`, `ma_coefficients`, `seasonal_ar_coefficients`, `seasonal_ma_coefficients`, `intercept` (R `Arima`'s mean).

Every parameter the spec uses must be given; each key is an error on any other model. Read AutoETS's choice with `ts_forecast_inspect_by` (reference/explain.md) and feed it back:

```sql
SELECT * FROM ts_forecast_by('sales', product_id, ds, y, 'ETS', 14, '1d',
    {model: 'AAA', seasonal_period: 7, alpha: 0.1, beta: 0.01, gamma: 0.2});
```

## AutoARIMA fit cost

A long seasonal period (m = 30 or 52 on hundreds of points, m = 24 hourly) makes one fit take minutes, which looks like a hang. Bound it with `max_models` (cap on the stepwise search, deterministic) or `time_budget_ms` (best model found in time; not reproducible across machines, ignored in Wasm). Both are errors on other models. If the period was auto-detected (e.g. 30 on weekly data), passing the right `seasonal_period` is often the better fix.

## Laplace

A streaming, likelihood-weighted mixture of simple leaves (EMA, drift, AR(1), damped Holt, seasonal, distribution families).

| `laplace_variant` | For |
|---|---|
| `'auto'` (default) | smooth continuous series |
| `'auto_aid'` | retail SKUs, intermittent counts; fewest negative forecasts on non-negative data |
| `'skaters'` | larger leaf set with stacking; slower, more robust |

`laplace_seasonal_batch_init: 1` starts the seasonal leaf from the last cycle: good for stable or shrinking seasonal amplitude, bad for growing amplitude or shifting phase (the forecast collapses to flat). `model_name` shows the state, e.g. `Laplace(auto_aid,seasonal=12)`.

On 24 k monthly M5 series: `Laplace` MAE 18.99 in 0.5 s, `AutoTheta` 19.33 in 0.7 s, `AutoETS` 19.91 in 15 s.

```sql
SELECT * FROM ts_forecast_by('sales', product_id, ds, y, 'Laplace', 14, '1d',
    {seasonal_period: 7, laplace_variant: 'auto_aid'});
```

## GARCH

`yhat` is the conditional volatility σ (standard deviation), not the variance: square it for σ². Fit on returns (log differences of prices), not price levels, which drive α + β towards 1. Needs at least `garch_p + garch_q + 10` observations.

```sql
CREATE OR REPLACE TABLE returns AS
SELECT 'A' AS asset_id, DATE '2024-01-01' + INTERVAL (i) DAY AS ds,
       0.5 * sin(i * 0.7) + 0.3 * cos(i * 0.3) AS y
FROM range(40) t(i);

SELECT asset_id, forecast_step, yhat AS volatility, yhat * yhat AS variance
FROM ts_forecast_by('returns', asset_id, ds, y, 'GARCH', 7, '1d', {garch_p: 1, garch_q: 1});
```

## Kalman

```sql
SELECT * FROM ts_forecast_by('sales', product_id, ds, y, 'Kalman', 14, '1d',
    {kalman_model: 'local_linear_trend'});
```

## Interval accuracy

Intervals follow R `forecast`: `Naive`, `SeasonalNaive`, `RandomWalkDrift`, `CrostonClassic`, `SESOptimized`, `ETS 'ANN'`, `Theta` and `AutoARIMA` (order, point forecast and 95 % interval) match R. `Holt`, `HoltWinters`, `ETS 'AAA'` / `'MAM'` and `AutoETS` differ from R on some series, mostly where R's optimiser stops at a looser fit. Per-model table: `docs/api/07-forecasting.md`.
