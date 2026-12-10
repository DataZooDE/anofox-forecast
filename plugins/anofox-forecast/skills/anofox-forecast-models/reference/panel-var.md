# Panel (global) models and VAR

## `ts_forecast_panel_by` — pool many short series

Fits one model's parameters across all series, then forecasts each series. Use when series are individually short but many and similar.

```text
ts_forecast_panel_by(source, group_col, date_col, target_col, method, horizon, frequency [, params])
  → group_col, forecast_step, date_col, yhat, model_name
```

| Method | For | Params |
|---|---|---|
| `'GlobalETS'` | shared seasonal dynamics | `seasonal_period` (0 or 1 = non-seasonal, default), `model_pool` (`'Reduced'` default, `'Complete'`) |
| `'GlobalTheta'` | trended panels | none |
| `'GlobalCroston'` | intermittent / spare parts | `croston_variant` (`'Classic'` default, `'SBA'`) |

- Series with fewer than 10 observations after alignment come back as rows with `model_name` `DROPPED: too_short`, not as an error; filter them.
- At least 3 series must remain, else an error.
- Point forecasts only (`yhat_lower` / `yhat_upper` are empty); add intervals with conformal prediction (backtest skill).
- `GlobalCroston` needs at least one series with 2 or more non-zero demands.
- `source` is a table name; materialise a CTE first.

```sql
CREATE OR REPLACE TABLE panel_sales AS
SELECT product_id, DATE '2024-01-01' + INTERVAL (i) DAY AS ds,
       20.0 + product_id * 3.0 + 0.6 * i + 5.0 * sin(2 * pi() * i / 7.0) AS y
FROM range(0, 40) t(i) CROSS JOIN (SELECT unnest([1, 2, 3]) AS product_id);

SELECT * FROM ts_forecast_panel_by('panel_sales', product_id, ds, y, 'GlobalETS', 14, '1d',
    MAP{'seasonal_period': '7'});
```

```sql
CREATE OR REPLACE TABLE panel_spares AS
SELECT item_id, DATE '2024-01-01' + INTERVAL (i) DAY AS ds,
       CASE WHEN (i + item_id) % 4 = 0 THEN 2.0 + (i % 3) ELSE 0.0 END AS qty
FROM range(0, 40) t(i) CROSS JOIN (SELECT unnest([1, 2, 3]) AS item_id);

SELECT * FROM ts_forecast_panel_by('panel_spares', item_id, ds, qty, 'GlobalCroston', 6, '1d',
    MAP{'croston_variant': 'SBA'});
```

## `ts_forecast_var_by` — several variables jointly

Vector autoregression VAR(p) over K columns of one table (no groups). Long output, one row per variable and step.

```text
ts_forecast_var_by(source, date_col VARCHAR, value_cols VARCHAR[], horizon, frequency [, p := 1])
  → variable, forecast_step, <date_col>, forecast_value, id, yhat, yhat_lower, yhat_upper, model_name, level
```

- Column names are strings here: `'ds'`, `['y1', 'y2']`.
- Lag order is `p := 2` (`order` is reserved in SQL).
- Needs n > K·p + 1 observations; all columns need the same number of valid values.
- Difference non-stationary columns first (`ts_diff_by`), or the coefficients are unstable.
- Point forecasts only: `yhat_lower`, `yhat_upper`, `level` are `NULL`; `yhat` = `forecast_value`.

```sql
CREATE OR REPLACE TABLE var_src AS
SELECT DATE '2020-01-01' + INTERVAL (i) DAY AS ds,
       0.6 * sin(i * 0.4) + 0.1 * cos(i * 0.2) AS y1,
       0.05 * sin(i * 0.4) + 0.7 * cos(i * 0.2) AS y2
FROM range(60) t(i);

SELECT variable, forecast_step, yhat
FROM ts_forecast_var_by('var_src', 'ds', ['y1', 'y2'], 14, '1d', p := 2)
ORDER BY variable, forecast_step;
```
