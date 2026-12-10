---
name: anofox-forecast-detection
description: >
  Find structure in time series with the anofox_forecast DuckDB extension.
  Use to detect the seasonal period before forecasting, find several
  seasonalities, measure or classify seasonality, detect changepoints and
  level shifts, find peaks and their timing, or decompose a series into
  trend, seasonal and remainder.
version: 2026.11.26
user-invocable: false
---

# anofox_forecast — detection and decomposition

**Extension:** `anofox_forecast` v2026.11.26 (Rust crate `anofox-forecast` v0.23.0) | **DuckDB:** v2.0.0 / v1.5.6 | every `ts_*` name also exists as `anofox_fcst_ts_*`

The `_by` table macros take `(source, group_col, date_col, value_col, …)` with `source` a table name string and return one row per group (or per point / event for `_long_by` / `_events_by` forms). They need the `json` extension; if it does not load by itself: `SET autoinstall_known_extensions = 1; SET autoload_known_extensions = 1;`.

Input must be on a regular grid without interior `NULL`s: fill gaps and impute first (data-prep skill). For array functions, an interior `NULL` is an error naming its position (wrap in `try(...)` to get `NULL`); leading and trailing `NULL`s are trimmed and per-point outputs then start at the first non-`NULL` value.

## Detect the seasonal period

```sql
SELECT product_id, primary_period, n_periods, method
FROM ts_detect_periods_by('sales', product_id, ds, y, MAP{});
```

Returns one row per group: `primary_period DOUBLE` (spectral methods give non-integer values such as 6.9 for a weekly cycle: round it), `periods` (array of `STRUCT(period, confidence, strength, amplitude, phase, …)`), `n_periods`, `method`. Pass `ROUND(primary_period)::INTEGER` as `seasonal_period` to the forecast (models skill); `1` means no season was found, so use a non-seasonal model. For a panel, take the most common one:

```sql
CREATE OR REPLACE TABLE periods AS
SELECT product_id, ROUND(primary_period)::INTEGER AS sp FROM ts_detect_periods_by('sales', product_id, ds, y, MAP{});

SELECT * FROM ts_forecast_by('sales', product_id, ds, y, 'AutoETS', 14, '1d',
    {seasonal_period: (SELECT mode() WITHIN GROUP (ORDER BY sp) FROM periods)::INTEGER});
```

- Params: `method` (default `'fft'`), `min_period` (2), `max_period` (n/2). `'autoperiod'` (FFT checked by ACF) is the robust general choice, `'acf'` suits noisy series, `'lomb_scargle'` irregular sampling, `'multi'` several periods. All 12 methods: [reference/periods.md](reference/periods.md).
- Needs at least 2 full cycles (FFT) or 3 (ACF); on short history `primary_period` may come back 1 (no season) although one exists.
- Several seasonalities (hourly data: 24 and 168): `MAP{'method': 'multi'}`, then read `periods`. `confidence` is not on a 0–1 scale (values in the hundreds are normal), and the candidates include harmonics: on hourly data with 24 and 168 the list also holds ≈ 2.5 and 5. Keep the top candidates that are plausible calendar cycles and round them; do not filter on a fixed confidence.

```sql
SELECT product_id, unnest(periods).period AS period, unnest(periods).confidence AS confidence
FROM ts_detect_periods_by('sales', product_id, ds, y, MAP{'method': 'autoperiod'});
```

## Is the series seasonal, and how?

```sql
SELECT product_id, is_seasonal, seasonal_strength, timing_classification, modulation_type
FROM ts_classify_seasonality_by('sales', product_id, ds, y, 7.0);
```

- `seasonal_strength` is the STL strength in [0, 1] (same as `ts_stats`'s `seasonality_strength`); `is_seasonal` = strength ≥ 0.3. Below 0.3 weak, 0.3–0.6 moderate, ≥ 0.6 strong.
- `timing_classification`: `'stable_seasonal'`, `'variable_timing'`, `'intermittent_seasonal'`, `'non_seasonal'`.
- `modulation_type`: `'stable'`, `'emerging'`, `'fading'`, `'oscillating'`, `'non_seasonal'`.
- Strength over time, peak timing, array functions: [reference/seasonality-peaks.md](reference/seasonality-peaks.md).

## Detect changepoints

Bayesian online changepoint detection; one row per input point with `is_changepoint` and `changepoint_probability` (the value column is not returned).

```sql
SELECT product_id, ds, changepoint_probability
FROM ts_detect_changepoints_by('sales', product_id, ds, y, MAP{'hazard_lambda': '100'})
WHERE is_changepoint;

-- one row per changepoint, for plots and alerts
SELECT * FROM ts_detect_changepoints_events_by('sales', product_id, ds, y);
```

- `hazard_lambda` (default 250) is the expected run length: lower finds more changepoints and more false alarms.
- `threshold` (0–1) flags points with probability ≥ threshold (never the first row).
- `deseasonalize` (`'auto'` default): on clearly seasonal series removes the seasonal cycle and a linear trend first, so the cycle does not raise changepoints. `'true'` forces it, `'false'` uses raw values. The removed linear trend can absorb a level shift late in the series: on 200 daily points with a weekly cycle, a +30 step at day 120 (3× the weekly amplitude) was missed with `'auto'` / `'true'`, which flagged a false point on an unshifted series instead, and was found on the right day with `'false'`. When looking for level shifts, run both and compare.
- Params, false-alarm rates, single-series and aggregate forms: [reference/changepoints.md](reference/changepoints.md).

## Find peaks

```sql
SELECT product_id, n_peaks, mean_period FROM ts_detect_peaks_by('sales', product_id, ds, y, MAP{});
```

Same algorithm as `scipy.signal.find_peaks`; `prominence` is in the data's units. One row per peak: `ts_detect_peaks_long_by`. Do peaks land at the same phase of the cycle: `ts_analyze_peak_timing_by` ([reference/seasonality-peaks.md](reference/seasonality-peaks.md)).

## Decompose

```sql
SELECT product_id, component, ds, value
FROM ts_mstl_decomposition_long_by('sales', product_id, ds, y, MAP{'seasonal_periods': '[7]'})
LIMIT 5;
```

- `ts_mstl_decomposition_by` (R `forecast::mstl`) returns one row per group with array columns `trend`, `seasonal` (one array per period), `remainder`, `periods`. `periods` comes back ascending and de-duplicated; periods needing ≥ n/2 points are dropped. Without `seasonal_periods` only a trend is fitted.
- `_long_by` gives `component` rows: `observed`, `trend`, `seasonal_<period>`, `remainder`.
- Remove a trend: `ts_detrend_by(source, group_col, date_col, value_col, method)`; classical or multiplicative decomposition of one array: `ts_decompose_seasonal`. Details: [reference/decomposition.md](reference/decomposition.md).
