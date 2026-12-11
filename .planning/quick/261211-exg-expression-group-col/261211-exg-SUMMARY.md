---
phase: quick-261211-exg
plan: 01
status: complete
---

# 261211-exg: expressions as the group column — summary

Executed inline, stacked on 261211-ckk (#326).

- Cause: 21 macros re-evaluated `group_col` on their own output (outer SELECT over an inner
  `GROUP BY group_col`, or over another `_by` macro's result), where the expression's input
  columns no longer exist. 41 others already evaluated it only in the source's scope.
- Fix: those outer references read the inner column by position (`#1`, `#2` for the date),
  which keeps the value and the column name; `ts_detect_peaks_long_by` puts `_rows` first in
  its join so key/date are columns 1/2; `ts_forecast_explain_long_by` orders by position.
  `#k` checked on DuckDB v2.0.0 and v1.5.6. No macro body changed for plain columns'
  results (full suite unchanged).
- Also: `ts_validate_timestamps_summary_by.invalid_groups` was in arbitrary order (found by
  the harness); now ordered.
- Test: `test/sql/correctness/expression_group_col.test` — 62 macros, expression result =
  materialised-key result row for row (EXCEPT ALL + counts). `ts_cv_hydrate_by` excluded
  (two tables; a folds table never holds the expression's inputs).
- Full suite 114 files / 7246 assertions pass; doc snippets 375 PASS 0 FAIL.
- Follow-up: skills (#325) say "column names, not expressions" — true for the released
  extension; change to "expressions work" once this ships.
