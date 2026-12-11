---
name: anofox-forecast-eda
description: >
  Explore and check time series in DuckDB with the anofox_forecast
  extension. Use to profile many series (length, gaps, trend and
  seasonality strength, intermittency), score data quality, test
  stationarity (ADF, KPSS), check whether model residuals are white noise,
  or extract tsfresh-style features for machine learning.
version: 2026.11.26
user-invocable: false
---

# anofox_forecast — profiling, quality, diagnostics, features

**Extension:** `anofox_forecast` v2026.11.26 (Rust crate `anofox-forecast` v0.23.0) | **DuckDB:** v2.0.0 / v1.5.6 | every `ts_*` name also exists as `anofox_fcst_ts_*`

A typical job: profile and score every series → drop or fix the weak ones (data-prep skill) → check stationarity where the model needs it → after forecasting, test the residuals. Table functions (`ts_stats`, `ts_data_quality`, `*_by`) are called in `FROM` with `source` as a table name string; `*_agg` aggregates take `(date, value)` directly, never `LIST(...)`. The diagnostics need the `json` extension; if it does not load by itself: `SET autoinstall_known_extensions = 1; SET autoload_known_extensions = 1;`.

## Profile and gate series

```sql
SELECT product_id, length, n_gaps, n_zeros, trend_strength, seasonality_strength, is_constant
FROM ts_stats('sales', product_id, ds, y, '1d', seasonal_period := 7);

-- quality score per series; the group column comes back as unique_id
SELECT unique_id, overall_score, is_short, n_gaps
FROM ts_data_quality('sales', product_id, ds, y, 14, '1d')
ORDER BY overall_score;
```

- `ts_stats(source, group_col, date_col, value_col, frequency, seasonal_period := 0)` returns 36 statistics per series (also as `ts_stats_by` and `ts_stats_agg(ds, y)`). `n_gaps` counts missing periods, `n_gap_runs` the gaps.
- `trend_strength` / `seasonality_strength` are STL strengths in [0, 1]: below 0.3 weak, 0.3–0.6 moderate, ≥ 0.6 strong (rules of thumb). `seasonal_period` `0` detects, `1` forces none; `seasonality_strength` is `NULL` without a usable period.
- `ts_data_quality(source, id_col, date_col, value_col, n_short, frequency)`: `overall_score` in [0, 1] from structural, temporal, magnitude and behavioural scores; `n_short` is the minimum length (14 daily, 12 monthly). Panel roll-up: `ts_data_quality_summary` (good ≥ 0.8, fair 0.5–0.8, poor < 0.5).
- All columns, scores and the summary forms: [reference/stats-quality.md](reference/stats-quality.md).

```sql
-- keep series worth forecasting
CREATE OR REPLACE TABLE forecastable AS
SELECT r.* FROM raw r
JOIN ts_data_quality('raw', product_id, ds, y, 14, '1d') q ON r.product_id = q.unique_id
JOIN ts_stats('raw', product_id, ds, y, '1d') s ON r.product_id = s.product_id
WHERE q.overall_score >= 0.6 AND s.length >= 30 AND NOT s.is_constant;
```

## Is the series stationary?

```sql
SELECT product_id, (stationarity).verdict, (stationarity).adf_p_value, (stationarity).kpss_p_value
FROM ts_stationarity_by('sales_data', product_id, ds, y);
```

`ts_stationarity_by` runs ADF and KPSS and returns `verdict`:

| `verdict` | ADF (H0 unit root) | KPSS (H0 stationary) | Do |
|---|---|---|---|
| `stationary` | rejects | does not reject | model as is |
| `trend_stationary` | does not reject | does not reject | remove the trend; confirm with `regression := 'ct'` |
| `difference_stationary` | rejects | rejects | difference (`ts_diff_by`) |
| `non_stationary` | does not reject | rejects | difference |
| `constant` / `NULL` | zero variance / too short or degenerate | | |

`regression := 'ct'` tests around a linear trend instead of a constant mean; a deterministic trend reading `non_stationary` under `'c'` usually reads `trend_stationary` under `'ct'`. Needs ~20–30+ observations. ADF matches statsmodels `adfuller(autolag="AIC")`, KPSS matches R `tseries::kpss.test` (p-values bounded to [0.01, 0.10]). Single tests `ts_adf_by`, `ts_kpss_by`: [reference/diagnostics.md](reference/diagnostics.md).

## Are the residuals white noise?

Test residuals (`y - fitted`), never the raw series, which almost always fails. Get them from `ts_forecast_fitted_by` (models skill) or a backtest.

```sql
SELECT series_id, (rd).lb_p_value, (rd).dw_interpretation, (rd).adequate
FROM ts_residual_diagnostics_by('resids', series_id, ds, e) AS t(series_id, rd);
```

`adequate` combines Ljung-Box (autocorrelation), Durbin-Watson (lag-1 autocorrelation, 2 = none) and Jarque-Bera (normality, which matters for interval coverage). Single tests and `fitted_params` for ARMA residuals: [reference/diagnostics.md](reference/diagnostics.md).

## Features for machine learning

```sql
SELECT * FROM ts_features_by('sales', product_id, ds, y);
```

117 tsfresh-compatible features per series (`mean`, `linear_trend_slope`, `autocorrelation_lag1`, …); list them with `ts_features_list()`. Leading/trailing `NULL`s are trimmed, an interior `NULL` is an error naming its position: impute first. Subsets and the aggregate form: [reference/features.md](reference/features.md).
