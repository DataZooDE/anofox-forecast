# API consistency audit for 1.0

**Build:** `main` @ `796db55f` (v2026.11.26, DuckDB v2.0.0) · **Date:** 2026-12-11 · **Data and scripts:** [`api-audit/`](api-audit/)

## Scope and method

156 public names: 91 table macros, 57 scalars, 8 aggregates, 3 table functions (each also under `anofox_fcst_`, except 23). Internal `_ts_*` names are excluded.

1. **Inventory.** Every public function, with type, parameters, parameter types and return type, from `duckdb_functions()` → `inventory.csv`.
2. **Signatures.** Positional vs. named parameters and their defaults, parsed from `src/macros/ts_macros.cpp`.
3. **Output schemas.** Every table-returning function (76) was called with input columns that are *not* the contract names (`store`, `day`, `units`). Each output's key, date and value columns were then classified. The existing tests use inputs already named `id` / `ds` / `y`, which hides most of what follows.

Re-run from the repo root: the three steps in `api-audit/audit.py`'s docstring (inventory query, `audit.py`, `analyze.py`).

## Summary

Every row is an inconsistency between functions that do the same kind of thing. "Affected" counts functions that deviate from the majority.

| # | Area | Majority | Deviations | Affected |
|---|---|---|---|---|
| 1 | Group column in output | caller's name (50) | literal `group_col` (7), `unique_id` (2), `id` (2) | 11 |
| 2 | Date column in output | caller's name (26) | `ds` (4), literal `date_col` (5), `date` + `ds` (1) | 9 |
| 3 | Date type | input type kept | DATE becomes TIMESTAMP | 3 |
| 4 | Value / target column | caller's name | `y` (2), `filled_value` next to the unfilled column (4), `diff_value` (1), `value` (6), `forecast_value` (1) | 14 |
| 5 | Forecast and interval names | `yhat` / `yhat_lower` / `yhat_upper` (`_by` family) | 4 other vocabularies | 9 |
| 6 | Parameter names | `source`, `group_col`, `value_col` | 7 other names for the first argument; `unique_id_col`; `target_col` / `actual_col` | 30+ |
| 7 | Parameter order and passing | `method, horizon, frequency`; `params` positional | `frequency` first; `params` named in 20, positional in 14 | 21 |
| 8 | Function names | `_by` = takes `group_col` | `_by` without a group column (13); grouped without `_by` (5); one name is both a scalar and a table macro (3); duplicate pairs (3) | 24 |
| 9 | Scalar / aggregate parameters | — | all unnamed (`col0`, `col1`, …) | 65 |
| 10 | Registration | — | no `anofox_fcst_` alias (23); foreign functions tagged as ours (55) | 78 |

Rows 1–8 are convention questions for the spec. Rows 9–10, and parts of 3 and 4, are defects that can be fixed without one.

## 1. Group column in the output

| Name in output | Functions |
|---|---|
| caller's name (`store`) | 50, the default |
| literal `group_col` | `ts_conformal_by`, `ts_conformal_apply_by`, `ts_conformal_calibrate`, `ts_cv_split_index_by`, `ts_fill_unknown_by`, `ts_interval_width_by`, `ts_validate_timestamps_by` |
| `unique_id` | `ts_data_quality`, `ts_data_quality_by` |
| `id` | `ts_forecast_exog_by`, `ts_forecast_var_by` (holds the variable name) |

## 2. Date column in the output

| Name in output | Functions |
|---|---|
| caller's name (`day`) | 26, among them `ts_cv_forecast_by`, `ts_forecast_panel_by`, `ts_forecast_fitted_by`, all data prep, the long forms |
| `ds` | `ts_forecast_by`, `ts_forecast_ensemble_by`, `ts_forecast_explain_long_by` |
| `date` **and** `ds` | `ts_forecast_exog_by` |
| literal `date_col` | `ts_conformal_by`, `ts_conformal_apply_by`, `ts_cv_split_index_by`, `ts_fill_unknown_by`, `ts_detect_changepoints` (single series) |

So a forecast (`ds`) and its own backtest (`day`) don't share a date column name. That made agents fail three of ten tasks in the skills evaluation.

## 3. Date type

Input `day DATE` becomes `TIMESTAMP` in `ts_forecast_exog_by` (`date`, `ds`), `ts_fill_unknown_by` and `ts_cv_split_index_by`. Every other function keeps the input type (`ts_forecast_by` has a test for it). A join to the source on the date then needs a cast.

## 4. Value / target column

| Output | Functions | Note |
|---|---|---|
| caller's name | data prep, folds, hydrate, mark-unknown | — |
| `y` | `ts_cv_forecast_by`, `ts_forecast_fitted_by` | target renamed |
| caller's name **unchanged** + `filled_value` | `ts_fill_nulls_const_by`, `_forward_by`, `_backward_by`, `_mean_by` | the value column keeps its `NULL`s; the documented prep pipeline therefore passed `NULL`s on |
| `diff_value` | `ts_diff_by` | original value dropped |
| `value` | `ts_metrics_by`, the long forms, events | long format, intended |
| `forecast_value` and `yhat` | `ts_forecast_var_by` | two names for one value |

## 5. Forecast and interval names

| Vocabulary | Where |
|---|---|
| `yhat`, `yhat_lower`, `yhat_upper`, `level` | `ts_forecast_by`, ensemble, exog, panel (`yhat` only), `ts_cv_forecast_by`, VAR (trailing) |
| `point_forecasts`, `lower_bounds`, `upper_bounds` | `ts_forecast`, `ts_forecast_exog` (single series, arrays) |
| `point_forecast`, `lower_<pct>`, `upper_<pct>` | `ts_forecast_agg`; the field name depends on `confidence_level` (`lower_90`, `lower_95`) |
| `point`, `lower`, `upper` (+ `yhat` copies) | `ts_conformal_by`, `ts_conformal_apply_by`, `ts_conformal_predict*`, `ts_bootstrap_*` |
| `forecast_value` (+ `yhat` copy) | `ts_forecast_var_by` |

That makes five vocabularies for the same three numbers. `ts_forecast_agg` also returns `forecast_timestamp` where the table forms say `ds`, and an internal-looking `date_col_name` field.

## 6. Parameter names

- **First argument (the table):** `source` (82); also `backtest_results` (2), `stats_table` (2), `forecast_results`, `ml_folds`, `cv_folds`, `source_table`, `results`.
- **Group:** `group_col` (61), `unique_id_col` (3: `ts_data_quality`, `_by`, `_summary`).
- **Value:** `value_col` (46), `target_col` (15, the forecasting functions), `actual_col` (14, metrics and conformal). Also `forecast_col`, `point_forecast_col`, `pred1_col` / `pred2_col`, `lower_col` / `upper_col`.

## 7. Parameter order and passing

- **Forecasting order:** `method, horizon, frequency` in `ts_forecast_by`, panel, explain-long; `members, horizon, frequency` in the ensemble. `ts_forecast_exog_by` alone takes **`frequency, method, horizon`**, with `method` / `horizon` as defaults (`'AutoARIMA'`, `12`), which no other forecasting function has.
- **`frequency`:** required in `ts_forecast_by`; absent in `ts_forecast` and `ts_forecast_agg` (detected from the dates).
- **`params`:** positional in 14 macros, named with default `MAP{}` in 20, absent in 57. Whether `MAP{}` must be written depends on the function.
- **Same argument, positional or named:** `ts_detrend_by(…, method)` positional, `ts_detrend_long_by(…, method := 'auto')` named.
- **Other:** `ts_forecast_var_by` takes the lag order as `p`, and its column arguments as strings (`'day'`, `['a', 'b']`) where every other macro takes bare columns. `ts_conformal_calibrate` has no date argument, while its siblings do.

## 8. Function names

- **`_by` has two meanings.** In 66 functions it means "takes `group_col`". In 13 it means "every other column is a key": the metric macros `ts_mae_by` … `ts_metrics_by`, and `ts_forecast_var_by` (single panel, no groups).
- **Grouped without `_by`:** `ts_stats`, `ts_data_quality`, `ts_data_quality_summary`, `ts_conformal_calibrate`, `ts_fill_forward_operator`. `ts_stats` / `ts_stats_by` and `ts_data_quality` / `ts_data_quality_by` are duplicate pairs.
- **The bare name `ts_X` has three meanings:**
  - a scalar over arrays (`ts_adf`, `ts_mae`, `ts_detrend`);
  - a single-series table macro (`ts_forecast`, `ts_detect_changepoints`, `ts_detect_periods`);
  - a grouped table macro (`ts_stats`, `ts_data_quality`).
- **One name, two kinds of function:** `ts_detect_peaks`, `ts_classify_seasonality` and `ts_analyze_peak_timing` are each a scalar *and* a table macro.
- **Exact duplicates:** `ts_features` and `ts_features_agg` are the same aggregate.

## 9. Scalar and aggregate parameters

All 65 scalars and aggregates have unnamed parameters (`col0`, `col1`, …). Named arguments don't work, and `duckdb_functions()` can't document them. `ts_mase` still registers the removed 3-argument overload, which fails at run time.

## 10. Registration

- **No `anofox_fcst_` alias** for 23 `ts_*` functions, among them `ts_detrend`, `ts_features`, `ts_seasonal_strength`, `ts_combine_keys`, `ts_features_list` and 11 period estimators. Full list in `analysis.txt`.
- **55 foreign functions tagged as ours.** Every `json_*` function, `->>`, `to_json`, even `st_asgeojson` carries `anofox.family = 'forecast'`. The tagging pass marks everything registered after its snapshot, and on DuckDB 2.0 that includes the linked `json` extension.

## Defects to fix regardless of the 1.0 decision

These don't depend on any convention:

- tag pollution (10);
- missing aliases (10);
- `ts_mase`'s dead overload (9);
- DATE becoming TIMESTAMP (3);
- `ts_fill_nulls_*_by` leaving the value column `NULL` (4): at least document it, better add the filled values under the value column's role;
- unnamed scalar parameters (9): adding names is additive.

## Decisions the spec has to make

| # | Question | Options | Functions changed if chosen |
|---|---|---|---|
| D1 | What is the group column called in outputs? | (a) the caller's name; (b) always `id`; (c) both, with `id` trailing (#326) | a: 11 · b: ~55 · c: 0 (additive) |
| D2 | What is the date column called? | (a) the caller's name; (b) always `ds`; (c) both | a: 9 · b: ~35 · c: 0 |
| D3 | What is the target / actual called? | (a) the caller's name; (b) always `y` | a: 2 · b: ~30 |
| D4 | Forecast vocabulary | `yhat` / `yhat_lower` / `yhat_upper` / `level` everywhere, incl. arrays and the aggregate | 7 |
| D5 | What does `_by` mean, and what's the name for a single series / an array? | e.g. `_by` = grouped table; no suffix = single-series table; `_agg` = aggregate; arrays get a distinct marker | 24 |
| D6 | Parameter names and order | `source, group_col, date_col, value_col, <specific…>, params := MAP{}`; `params` always named and optional | ~35 |
| D7 | Deprecated names | keep the 12 metric `_by` macros and `ts_fill_forward_operator` as frozen aliases, or remove them at 1.0 | 13 |
| D8 | Compatibility at 1.0 | one announced break + migration guide; legacy aliases where a name changes; for output shapes, a legacy setting or a hard break | — |

**Two ends of the range:**
- **Purely additive** (D1c, D2c, D3a): no existing SQL breaks, but the old names stay alongside the new ones forever.
- **Caller names everywhere** (D1a, D2a, D3a, plus D4–D6): about 40 functions change shape or signature once at 1.0; after that, one rule applies to everything.

## How to keep it consistent after 1.0

- **CI API snapshot:** names, parameter lists and output columns with types, generated from this inventory and the non-contract-name calls. Any diff fails until the snapshot is updated in the same PR.
- **Convention test:** this audit's classification, run in CI and asserting the spec's rules for every function.
