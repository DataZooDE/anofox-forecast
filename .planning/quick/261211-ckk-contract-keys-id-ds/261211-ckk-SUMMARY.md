---
phase: quick-261211-ckk
plan: 01
status: complete
---

# 261211-ckk: contract keys id / ds — summary

- `src/macros/ts_macros.cpp`: `contract_keys` map + `WithContractKeys`, applied in
  `CreateTableMacro` (also to the `anofox_fcst_` aliases). The body is wrapped as
  `SELECT unnest(struct_update(_r, id := struct_extract_at(_r, k), ...)) FROM (body) _r`;
  `ts_cv_forecast_by` re-applies its `ORDER BY 1, 2, 3`. `struct_update` / `struct_extract_at`
  checked on DuckDB v2.0.0 and v1.5.6.
- 18 producers gain trailing `id` and/or `ds` only where missing. `ts_cv_folds_by` left out
  (intermediate table, already keeps caller names, size matters; a test pins "no y").
- Expression group columns: `ts_forecast_by` already rejected them before this change
  (outer SELECT re-evaluates the expression), so not a regression; quoted names with spaces
  covered instead.
- Tests: 8 column-pin tests updated (trailing additions only), new section in
  `correctness/contract.test` with non-contract input names. Full suite: 113 files, all pass.
  Doc snippets full scan: 374 PASS, 0 FAIL.
- Docs: `docs/api/00-api-design.md` key-columns paragraph + runnable example; CHANGELOG.
- Follow-up: skills (PR #325) can say "join on id, ds" once this ships.
