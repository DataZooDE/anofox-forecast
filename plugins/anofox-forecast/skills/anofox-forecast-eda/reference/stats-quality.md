# Statistics and data quality

## `ts_stats` columns

`length`, `n_nulls`, `n_nan`, `n_zeros`, `n_positive`, `n_negative`, `n_unique_values`, `is_constant`, `n_zeros_start`, `n_zeros_end`, `plateau_size`, `plateau_size_nonzero`, `mean`, `median`, `std_dev`, `variance`, `min`, `max`, `range`, `sum`, `skewness`, `kurtosis`, `tail_index`, `bimodality_coef`, `trimmed_mean`, `coef_variation`, `q1`, `q3`, `iqr`, `autocorr_lag1`, `trend_strength`, `seasonality_strength`, `entropy`, `stability`, and from the dates `expected_length`, `n_gaps` (missing periods), `n_gap_runs` (gaps).

- `skewness` / `kurtosis`: scipy `bias=False` (G1, excess G2). `bimodality_coef`: SAS small-sample formula. `entropy`: approximate entropy (m = 2, r = 0.2·sd), `NULL` with interior missing values or < 3 values.
- `is_constant` is relative to scale: `max - min <= 1e-10 * max(1, max|x|)`; not the same as `n_unique_values = 1`.
- `trend_strength = max(0, 1 - Var(R)/Var(T+R))`, `seasonality_strength = max(0, 1 - Var(R)/Var(S+R))` from an R-faithful STL (MSTL with several periods, reporting the largest; `supsmu` trend without a period). `seasonality_strength` is `NULL` when no period is usable (`n <= 2 * seasonal_period`, none detected, or `seasonal_period := 1`) or the seasonal variance is zero. A random walk gives ≈ 0.09, AirPassengers ≈ 0.94.

```sql
SELECT product_id, ts_stats_agg(ds, y).mean AS mean, ts_stats_agg(ds, y).seasonality_strength AS seas
FROM sales GROUP BY product_id;

-- panel summary over a materialised ts_stats result (one argument: its table name)
CREATE OR REPLACE TABLE sales_stats AS SELECT * FROM ts_stats_by('sales', product_id, ds, y, '1d');
SELECT * FROM ts_stats_summary('sales_stats');
```

## `ts_data_quality`

`ts_data_quality(source, unique_id_col, date_col, value_col, n_short, frequency)` (also `ts_data_quality_by`) → `unique_id` (the group column, renamed), `overall_score`, `structural_score`, `temporal_score`, `magnitude_score`, `behavioral_score`, `n_gaps`, `n_gap_runs`, `n_missing`, `is_constant`, `is_short`.

- `frequency` `NULL` or `''` detects it from the dates.
- `temporal_score = clamp(1 - 5 * n_gaps / expected_length, 0, 1)`.
- `behavioral_score` penalises constancy, robust outliers and long zero runs, not autocorrelation.
- `ts_data_quality_agg(ds, y)`: same STRUCT with `n_short` fixed at 30 and frequency detected; `NULL` values count as missing.
- `ts_data_quality_summary(source, id_col, date_col, value_col, n_short)` → `n_total`, `n_good`, `n_fair`, `n_poor`, `n_unassessed` (no usable dates; excluded from `avg_score`), `avg_score`.

```sql
SELECT * FROM ts_data_quality_summary('sales', product_id, ds, y, 14);
```

Also: `ts_quality_report` (readable report), `ts_validate_timestamps_summary_by(source, group_col, date_col, expected_timestamps)` (gaps, duplicates, irregular spacing against an expected grid).
