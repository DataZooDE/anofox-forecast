# Changepoints

Bayesian online changepoint detection (Adams & MacKay 2007). The series is standardised by its median and a robust scale first, so results do not depend on level or units. `ts_detect_changepoints_by`, `ts_detect_changepoints_events_by` and `ts_detect_changepoints_agg` share the params and return the same flags for the same input.

| Key | Default | Meaning |
|---|---|---|
| `hazard_lambda` | 250 | expected run length between changepoints; lower → more changepoints, more false alarms |
| `threshold` | unset | in [0, 1]: `is_changepoint = changepoint_probability >= threshold` for every row after the first. Unset: a point is flagged when the most likely run length resets |
| `deseasonalize` | `'auto'` | `'auto'` / `'true'` / `'false'` (or `1` / `0`). Removes the STL seasonal component and a linear trend before detection. `'auto'` does so only for clearly seasonal series (usable period, ≥ 3 cycles, STL strength ≥ 0.5). When deseasonalised and `threshold` is unset, the threshold is 0.5 |
| `seasonal_period` | 0 (detect) | integer ≥ 0, used when deseasonalising |

An invalid value is an error naming the key.

`changepoint_probability` is P(this point starts a new run). False alarms on 100 white-noise series of the test length: about 20 in total at `hazard_lambda` 250, 11 at 500, 5 at 1000; a 3σ step is still found within 3 points in ~94 % of cases at each setting.

## Forms

- `ts_detect_changepoints_by(source, group_col, date_col, value_col, params)` → `<group_col>, <date_col>, is_changepoint, changepoint_probability` per point (no value column).
- `ts_detect_changepoints_events_by(source, group_col, date_col, value_col, params := MAP{})` → one row per changepoint: `<group_col>, <date_col>, kind = 'changepoint', severity` (`'alarm'` if probability ≥ 0.5, else `'warning'`), `value` = probability.
- `ts_detect_changepoints(source, date_col, value_col, params)` — one series; unlike the `_by` form it returns the value column: `<date_col>, <value_col>, is_changepoint, changepoint_probability`.
- `ts_detect_changepoints_agg(date, value, params)` — aggregate.

```sql
-- ignore the weekly cycle, flag only a sustained level shift
SELECT product_id, ds
FROM ts_detect_changepoints_by('sales', product_id, ds, y, MAP{'deseasonalize': 'true', 'threshold': '0.5'})
WHERE is_changepoint;
```

There is no SQL PELT.
