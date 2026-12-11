---
phase: quick-261211-cnm
plan: 01
status: complete
requirements: [#334, #331, #332]
---

# 261211-cnm: outputs keep the caller's names (epic #340, step 1) — summary

Executed inline, stacked on #341 (feat/api-defects). Plan: 261211-acp, step 1.

- Technique: an empty first `UNION ALL` branch names the columns,
  `SELECT group_col, date_col, _out.* EXCLUDE (__ts_g, __ts_d) FROM query_table(src), _out WHERE false`,
  then `UNION ALL SELECT * FROM _out`. Works for expressions as `group_col`; the optimizer
  prunes the branch (one scan in EXPLAIN). Where a CTE could keep the key column itself,
  `#1` instead (data_quality, interval_width_by).
- #332 in-place fill: `COALESCE(COLUMNS(*), CASE WHEN alias(COLUMNS(*)) = alias(value_col)
  THEN cast_to_type(<fill>, COLUMNS(*)) END)` under the naming branch `SELECT * FROM src WHERE false`.
  Keeps column order, name and type; the window is computed once. Checked on stock DuckDB
  v1.5.6 and v2.0.0. Mean fill uses CASE (not COALESCE) so NaN is replaced too.
- #331: exog_by casts future dates to the input type (`cast_to_type(_fdt, ANY_VALUE(date))`);
  fill_unknown_by and cv_split_index_by output the original date column.
- `ts_conformal_apply_by` reads the calibration key by position (first column), so old
  (`group_col`) and hand-built calibration tables still work.
- `ts_cv_forecast_by`: the native guesses key/date names from the folds layout and calls the
  target `y`; the macro reads its output by position and renames.
- 21 functions changed (CHANGELOG table). New test `test/sql/correctness/caller_names.test`
  (shapes + join-back + fill semantics); 24 test files re-pinned.
- Full suite 115 files / 7344 assertions pass; doc snippets 372 PASS, 2 FAIL (eda skill,
  fixed with the skills after merging #325). Every example runs to its end except a
  pre-existing `ols_fit_predict_by` (anofox_statistics) list_value binder error in
  examples/backtesting/synthetic_backtest_examples.sql, hidden before behind the `y` error.
