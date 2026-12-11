---
phase: quick-261210-sko
plan: 01
status: complete
---

# 261210-sko: token-optimised anofox-forecast skills — summary

Executed inline (eval agents approved by the user). Method of anofox-ml #116 / credentia #1298.

## Size (words)

| | before | after |
|---|---|---|
| descriptions (always loaded) | 297 | 224 (−25 %) |
| SKILL.md bodies | 15,163 | 3,905 (−74 %) |
| reference/*.md (on demand) | — | 5,624 |

Agents in the eval read the 5 descriptions plus 1–3 bodies and 0–3 reference files per task.

## Verification

- `scripts/check_doc_snippets.py` full scan on a HEAD build (DuckDB v2.0.0): 366 PASS, 0 FAIL, 0 STALE.
  The checker now registers every table a setup block creates (it kept only the first), the
  skill synopsis keys are gone (signatures are `text` fences), stale `_ts_backtest_native`
  removed-name entry dropped.
- Prose claims checked against `duckdb_functions()` / DESCRIBE.
- Task eval: 10 tasks, each by a fresh agent seeing only the skills, SQL run against the build,
  scored with a fixed rubric (pass = runs and meets the task's key criterion).

  | | old skills | new, round 1 | new, final |
  |---|---|---|---|
  | passes | 5/10 | 4/10 | 10/10 |
  | agent tokens per task (avg) | 93.9 k | 74.8 k | — |

  Old fails T3 T5 T6 T7 T8; new round 1 also T1 (HoltWinters as first pick, since fixed).
  Final: T1 T2 T3 T5 T6 T7 T8 re-run on the final text; T4 T9 T10 passed in round 1.
  T6 needed two more rounds: column names differ per function (`ts_cv_forecast_by` keeps the
  date name, `ts_forecast_by` → `ds`, conformal outputs → literal `group_col`/`date_col`); the
  backtest examples now use `daily_sales(product_id, date, quantity)` so the renames show.

## Facts fixed (several were wrong in the old skills too)

- `ts_fill_nulls_*_by` keep the value column and add `filled_value`; the documented prep
  pipeline passed NULLs on. Now swaps it in (`EXCLUDE (filled_value) REPLACE (filled_value AS y)`).
- `ts_mark_unknown_by` / `ts_fill_unknown_by` work on a cut-off date, not a sentinel;
  `ts_validate_timestamps_by` checks expected dates.
- `ts_forecast_by` names the date column `ds`; `ts_forecast_exog_by` names the group column `id`.
- `ts_cv_forecast_by` returns test rows only, target renamed `y` (now explicit).
- `ts_cv_hydrate_by` masks test rows and returns VARCHAR columns.
- `primary_period` is non-integer (6.9 for weekly): round it; `'multi'` confidence is not 0–1
  and includes harmonics.
- HoltWinters / Holt no longer first picks (fixed smoothing: intervals 40× AutoETS's).
- Changepoints: `deseasonalize` 'auto'/'true' missed a late +30 level shift and raised a false
  one; 'false' found it. Skill says to compare both. Extension behaviour, follow-up issue.
