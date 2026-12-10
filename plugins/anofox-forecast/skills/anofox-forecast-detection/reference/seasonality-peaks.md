# Seasonality measures and peaks

## `ts_classify_seasonality_by`

`ts_classify_seasonality_by(source, group_col, date_col, value_col, period DOUBLE)` → `<group_col>, timing_classification, modulation_type, has_stable_timing, timing_variability, seasonal_strength, is_seasonal, cycle_strengths DOUBLE[], weak_seasons BIGINT[]`. Also as `ts_classify_seasonality` (array) and `ts_classify_seasonality_agg`.

The label sets are exactly: `timing_classification` ∈ `stable_seasonal`, `variable_timing`, `intermittent_seasonal`, `non_seasonal`; `modulation_type` ∈ `stable`, `emerging`, `fading`, `oscillating`, `non_seasonal`. `seasonal_strength` is `NULL` without a usable period.

## Strength over arrays

Over `LIST(y ORDER BY ds)`:

- `ts_seasonal_strength(values, period [, method])` — `method` `'variance'` (default, alias `'var'`) or `'spectral'` (`'spec'`, `'fft'`); the series is linearly detrended first. Any other method or a non-positive period is an error.
- `ts_seasonal_strength_windowed` — strength per window, to see seasonality appear or fade.
- `ts_analyze_seasonality` — period, seasonal and trend strength in one STRUCT; `trend_strength` is |r| of the linear fit.
- `ts_detect_seasonality`, `ts_detect_seasonality_changes` — is there a season, and where does it change.
- `ts_detect_amplitude_modulation` — growing or shrinking seasonal amplitude.

```sql
SELECT product_id, ts_seasonal_strength(LIST(y ORDER BY ds), 7) AS strength
FROM sales GROUP BY product_id;
```

## Peaks

`ts_detect_peaks_by(source, group_col, date_col, value_col, params)` → `<group_col>, peaks` (array of per-peak STRUCTs), `n_peaks`, `inter_peak_distances`, `mean_period`.

- A port of `scipy.signal.find_peaks` (`wlen=None`): `prominence` is in the data's units (not 0–1); a plateau reports its middle index; `min_distance` ≤ 1 applies no distance filter.
- `ts_detect_peaks_long_by(source, group_col, date_col, value_col, params := MAP{})` → one row per peak at its source row: `<group_col>, <date_col>, kind = 'peak', value, prominence`.
- `ts_analyze_peak_timing_by(source, group_col, date_col, value_col, period, params)` — how tightly peaks cluster at one phase of the cycle (do weekly peaks always fall on Saturday?).
- Array forms: `ts_detect_peaks`, `ts_analyze_peak_timing`.

```sql
SELECT * FROM ts_detect_peaks_long_by('sales', product_id, ds, y) LIMIT 5;
```
