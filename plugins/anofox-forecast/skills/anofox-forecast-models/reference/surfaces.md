# Single-series and aggregate forecasts

Same models, params and errors as `ts_forecast_by`.

## `ts_forecast` — one series

No `group_col`, no `frequency`. Returns one row of arrays.

```text
ts_forecast(source, date_col, target_col, method, horizon, params)
  → point_forecasts DOUBLE[], lower_bounds DOUBLE[], upper_bounds DOUBLE[], model_name, aic, bic, …
```

```sql
CREATE OR REPLACE TABLE s AS
SELECT DATE '2024-01-01' + INTERVAL (g) DAY AS d, 10 + g * 0.5 + 3 * sin(g) AS y
FROM range(0, 40) t(g);

SELECT * FROM ts_forecast('s', d, y, 'AutoETS', 7, MAP{});
```

## `ts_forecast_agg` — inside `GROUP BY`

```text
ts_forecast_agg(date_col, value_col, method, horizon, params)
  → STRUCT(point_forecast DOUBLE[], lower_90 DOUBLE[], upper_90 DOUBLE[], model_name,
           insample_fitted DOUBLE[], error_message, …)
```

- Pass the columns directly, not `LIST(...)`.
- The bound fields are named after `confidence_level`: `lower_95` / `upper_95` at 0.95. `confidence_level` must be a constant.
- Interior `NULL` values are interpolated; a trailing `NULL`-valued row still anchors the forecast origin; only a `NULL` timestamp drops a row. The frequency is detected from the dates.
- `insample_fitted` is the model's own fitted values; warm-up positions (e.g. ARIMA differencing) are `NULL`, and the array is empty when the model's fitted length does not match the input.

```sql
SELECT product_id, (fc).point_forecast, (fc).lower_90, (fc).model_name
FROM (SELECT product_id, ts_forecast_agg(ds, y, 'AutoETS', 12, MAP{}) AS fc
      FROM sales GROUP BY product_id);
```

Over a window frame it refits per row, giving rolling-origin forecasts (backtest skill).
