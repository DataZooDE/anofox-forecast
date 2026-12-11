# Cross-validation details

## `ts_cv_folds_by` params

| Key | Default | Meaning |
|---|---|---|
| `window_type` | `'expanding'` | `'expanding'` (train grows), `'fixed'` / `'sliding'` (train window moves) |
| `min_train_size` | 1 | minimum train length (fixed / sliding) |
| `initial_train_size` | auto | periods before the first fold |
| `skip_length` | horizon | periods between fold starts (1 = every origin) |
| `gap` | 0 | periods between train end and test start (forecast made before the latest data arrive) |
| `embargo` | 0 | periods excluded from training after the previous test window |
| `clip_horizon` | false | allow a shorter last test window at the series end |

Folds are by position, so every frequency works (monthly, quarterly too). The input must be gap-free on a regular grid.

```sql
CREATE OR REPLACE TABLE cv_folds AS
SELECT * FROM ts_cv_folds_by('clean', product_id, ds, y, 4, 7, {window_type: 'sliding', min_train_size: 56});
```

Other ways to make folds: `ts_cv_split_by` (custom cut-off dates), `ts_cv_split_folds_by` (given fold boundaries), `ts_cv_split_index_by` (index only, saves memory); signatures in `docs/api/08-cross-validation.md`.

## Extra columns: `ts_cv_hydrate_by`

`ts_cv_hydrate_by(cv_folds, source, group_col, date_col, unknown_features VARCHAR[], params := MAP{})` joins columns of `source` onto the folds for features **not known in advance** (observed weather, actual footfall): train rows get the real values, test rows a fill, so the backtest cannot peek. `params` `strategy`: `'last_value'` (default, last train value per group and fold), `'null'`, or `'default'` with `fill_value`. The hydrated columns keep their source types; a name that is not a column of `source` is an error. Features known in advance (planned promotions, calendar) need no masking: join them onto the folds by group and date.

```sql
CREATE OR REPLACE TABLE folds AS SELECT * FROM ts_cv_folds_by('clean', product_id, ds, y, 3, 12, MAP{});
CREATE OR REPLACE TABLE feats AS
SELECT product_id, ds, (ds::DATE - DATE '2020-01-01') % 14 = 0 AS promo FROM clean;

SELECT * FROM ts_cv_hydrate_by('folds', 'feats', product_id, ds, ['promo']) LIMIT 5;
```

## Leakage check

`ts_check_leakage(source, is_test_col, params)` with a boolean test-flag column:

```sql
CREATE OR REPLACE TABLE folds_flagged AS SELECT *, split = 'test' AS is_test FROM folds;
SELECT * FROM ts_check_leakage('folds_flagged', is_test, MAP{});
```

## Rolling-origin forecasts with a window

`ts_forecast_agg` over a window frame refits at every row: a forecast from every origin.

```sql
SELECT product_id, ds, y, (fc).point_forecast[1] AS yhat_next, (fc).error_message
FROM (SELECT product_id, ds, y,
             ts_forecast_agg(ds::TIMESTAMP, y, 'SES', 1, MAP{}) OVER (
                 PARTITION BY product_id ORDER BY ds ROWS BETWEEN 59 PRECEDING AND 1 PRECEDING) AS fc
      FROM clean);
```

A frame too short for the model gives `error_message` and empty lists instead of failing; the first (empty) frame is `NULL`. One fit per row: bound the frame for slow models, and prefer folds when a few origins suffice.

## AutoEnsemble in CV

`ts_cv_forecast_by` runs `'AutoEnsemble'` with its default `top_k` and combination; for other settings forecast fold by fold (`examples/forecasting/ensemble_intervals.sql`).

## Memory

`ts_estimate_backtest_memory(n_series, n_dates, folds, horizon)` → estimated bytes.

```sql
SELECT ts_estimate_backtest_memory(1000, 365, 5, 14) AS bytes;
```
