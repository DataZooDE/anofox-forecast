---
name: anofox-forecast-data-prep
description: >
  Prepare raw time series in DuckDB with the anofox_forecast extension
  before forecasting or backtesting. Use to fill missing dates, impute
  NULLs, drop short, constant or all-zero series, trim leading or trailing
  zeros, difference a series, or combine, split and aggregate hierarchical
  keys (region, store, item).
version: 2026.11.26
user-invocable: false
---

# anofox_forecast — data preparation

**Extension:** `anofox_forecast` v2026.11.26 (Rust crate `anofox-forecast` v0.23.0) | **DuckDB:** v2.0.0 / v1.5.6 | every `ts_*` name also exists as `anofox_fcst_ts_*`

Forecasting, detection and `ts_cv_folds_by` need each series on a regular grid with no interior `NULL`s. A typical job: fill missing dates → impute → drop series that cannot be forecast → check (eda skill). It is done when every remaining series is gap-free and `ts_stats` shows `n_gaps = 0` and `n_nulls = 0`.

**Materialise every step.** The `_by` macros take a table name string, and chaining them through CTEs can silently return 0 rows under parallel execution. Write each step to a table:

```sql
CREATE OR REPLACE TABLE p1 AS SELECT * FROM ts_fill_gaps_by('raw', product_id, ds, y, '1d');
CREATE OR REPLACE TABLE p2 AS
SELECT * EXCLUDE (filled_value) REPLACE (filled_value AS y) FROM ts_fill_nulls_const_by('p1', product_id, ds, y, 0.0);
CREATE OR REPLACE TABLE p3 AS SELECT * FROM ts_drop_short_by('p2', product_id, 30);
CREATE OR REPLACE TABLE prepared AS SELECT * FROM ts_drop_constant_by('p3', product_id, y);
```

## Fill missing dates

`ts_fill_gaps_by(source, group_col, date_col, value_col, frequency)` inserts the missing dates with `NULL` values; it takes exactly these 5 arguments. Frequencies: `'1d'`, `'1h'`, `'30m'`, `'1w'`, `'1mo'`, `'1q'`, `'1y'`, or `'1 day'`. Monthly and coarser keep the day of month: a month-end series stays on month ends (2024-01-31 → 2024-02-29 → 2024-03-31).

## Impute NULLs

The `ts_fill_nulls_*_by` macros leave the value column unchanged and add the filled series as `filled_value`. Swap it in with `SELECT * EXCLUDE (filled_value) REPLACE (filled_value AS y)`, or the next step still sees the `NULL`s.

| Function | Fills with |
|---|---|
| `ts_fill_nulls_const_by(source, group_col, date_col, value_col, value)` | a constant: `0.0` for sales counts where no row means no sale |
| `ts_fill_nulls_forward_by(source, group_col, date_col, value_col)` | last value; a leading `NULL` run stays `NULL` |
| `ts_fill_nulls_backward_by(…)` | next value; a trailing `NULL` run stays `NULL` |
| `ts_fill_nulls_mean_by(…)` | the series mean (`NaN` counts as missing) |

There is no linear interpolation. To fill every `NULL` of a level series, run forward then backward:

```sql
CREATE OR REPLACE TABLE f1 AS
SELECT * EXCLUDE (filled_value) REPLACE (filled_value AS y) FROM ts_fill_nulls_forward_by('p1', product_id, ds, y);
CREATE OR REPLACE TABLE f2 AS
SELECT * EXCLUDE (filled_value) REPLACE (filled_value AS y) FROM ts_fill_nulls_backward_by('f1', product_id, ds, y);
```

Values not yet known after a cut-off date (a future regressor): `ts_mark_unknown_by(source, group_col, date_col, cutoff_date)` adds `is_unknown`; `ts_fill_unknown_by(source, group_col, date_col, value_col, cutoff_date, params)` fills them (`strategy` `'last_value'` default, `'null'`, `'default'` with `fill_value`).

## Drop or trim series

| Function | Removes |
|---|---|
| `ts_drop_short_by(source, group_col, min_length)` | series with fewer rows |
| `ts_drop_constant_by(source, group_col, value_col)` | constant series (relative to scale) and those with < 2 values |
| `ts_drop_gappy_by(source, group_col, value_col, max_gap_ratio)` | series whose gap share exceeds the ratio (0.1 = 10 %) |
| `ts_drop_zeros_by` | all-zero series |
| `ts_drop_leading_zeros_by`, `ts_drop_trailing_zeros_by`, `ts_drop_edge_zeros_by` | zeros before launch / after discontinuation / both |

## Transform

- `ts_diff_by(source, group_col, date_col, value_col, diff_order [, seasonal_lag := 1])`: `diff_order` 2 is the second difference `y[t] − 2y[t−1] + y[t−2]`; a seasonal difference `y[t] − y[t−7]` is `diff_order 1, seasonal_lag := 7`. The first `diff_order × seasonal_lag` rows per series are `NULL`.
- `ts_detrend_by(source, group_col, date_col, value_col, method)`: removes a fitted trend (detection skill).
- `ts_validate_timestamps_by(source, group_col, date_col, expected_timestamps DATE[])`: which expected dates each series lacks (`is_valid`, `n_missing`, `missing_timestamps`).

```sql
SELECT * FROM ts_diff_by('clean', product_id, ds, y, 1, seasonal_lag := 7) LIMIT 10;
```

## Hierarchical keys

`ts_combine_keys`, `ts_split_keys`, `ts_aggregate_hierarchy`, `ts_validate_separator` take a subquery `(SELECT date_col, value_col, id_col1, id_col2, …)`, ids from broadest to finest, and a params MAP (`separator`, default `'|'`; `aggregate_keyword`, default `'AGGREGATED'`). Check the separator does not occur in the ids with `ts_validate_separator`. `ts_aggregate_hierarchy` returns `unique_id`, the date and the summed value for every level: `AGGREGATED|AGGREGATED|AGGREGATED` is the total, `R1|AGGREGATED|AGGREGATED` a region; a level whose values are all `NULL` on a date stays `NULL`.

```sql
CREATE OR REPLACE TABLE h AS
SELECT DATE '2024-01-01' + INTERVAL (i) DAY AS ds, 10.0 + (i % 7) AS y,
       'R1' AS region_id, 'S' || (i % 2) AS store_id, 'SKU01' AS item_id
FROM range(0, 60) t(i);

-- one combined id column
SELECT * FROM ts_combine_keys((SELECT ds, y, region_id, store_id, item_id FROM h), MAP{'separator': '|'}) LIMIT 3;

-- sums at every level of region / store / item
SELECT * FROM ts_aggregate_hierarchy((SELECT ds, y, region_id, store_id, item_id FROM h), MAP{}) LIMIT 3;
```

Prepare training and test data together, then split at the cut-off, so gap filling and dropping decide the same way for both.
