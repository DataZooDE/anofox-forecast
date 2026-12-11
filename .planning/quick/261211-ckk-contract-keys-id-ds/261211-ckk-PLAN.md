---
phase: quick-261211-ckk
plan: 01
type: execute
requirements: []
---

# 261211-ckk: consistent output keys — every row result carries `id` and `ds`

Executed inline. Found by the skills task evaluation (261210-sko): output column names
differ per producer (`ts_forecast_by` → caller group + `ds`; `ts_cv_forecast_by` → caller
group + caller date; `ts_forecast_exog_by` → `id`, `date`, `ds`; conformal → literal
`group_col` / `date_col`; `ts_data_quality` → `unique_id`). Agents failed 3 tasks on it.

Additive only (permanent API compatibility): no column renamed or removed.

1. Rule: every result with one row per series (and date) also carries the integration
   contract keys `id` (series) and `ds` (date), as trailing columns, added only where
   missing — `struct_update` on the row struct, keys taken by position so expression
   group columns keep working; same-named callers see no change.
2. Implemented once in `CreateTableMacro` via a name → keys map (macro bodies unchanged).
3. Tests: contract.test with non-contract input names (store/day/units); existing suite.
4. Docs: 00-api-design.md contract section, CHANGELOG.
