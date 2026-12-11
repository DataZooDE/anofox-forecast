---
phase: quick-261211-acp
plan: 01
type: execute
requirements: [#334, #335, #337, #336, #331, #332, #333, #339]
---

# 261211-acp: API consistency (epic #340) — plan for the remaining steps

Decided 2026-12-11 (comments on #334/#335/#337/#338): break now, no legacy mode, renamed
functions keep their old names as aliases. Evidence: .planning/research/API-AUDIT-1.0.md.

## Done
- #327 expressions as group_col (63 macros; positional `#k` pass-through).
- #341 #328 tag only own functions; #329 generic missing-alias pass. #330 closed (deliberate stub).
- #326 closed (additive id/ds contradicts #334).

## Merge order
#327 → #325 (skills; it describes #327) → #341 → the PRs below. Each PR below updates the skills in the same PR.

## Next PRs (one each)
1. **#334 caller's names + #331 + #332** — outputs keep the caller's group/date/target names.
   Technique (checked on 2.0 and 1.5.6): name template branch
   `SELECT group_col, …, date_col, … FROM query_table(src) WHERE false UNION ALL SELECT #1, …`
   (column names come from the first branch; works for expressions). Types:
   `cast_to_type(x, date_col)` keeps the input date type (#331).
   Functions: conformal ×3 (group_col/date_col), cv_split_index_by, fill_unknown_by,
   interval_width_by, validate_timestamps_by (group_col); data_quality(_by) (unique_id);
   forecast_by, ensemble_by, explain_long_by (ds → caller date); exog_by (id/date/ds);
   cv_forecast_by, fitted_by (y → caller target); diff_by (diff_value); fill_nulls ×4
   (fill the value column itself, drop filled_value — #332).
2. **#335 vocabulary** — yhat/yhat_lower/yhat_upper/level on ts_forecast, ts_forecast_exog
   (arrays), ts_forecast_agg (struct fields; drop lower_<pct> naming), conformal/bootstrap
   scalars + conformal tables (drop point/lower/upper), VAR (drop forecast_value).
3. **#337 parameters** — `source, group_col, date_col, value_col, …, params := MAP{}`;
   rename first args (backtest_results, ml_folds, …), unique_id_col, target_col/actual_col;
   exog_by order → method, horizon, frequency; params named + optional everywhere.
4. **#336 naming** — needs a written proposal first (what `_by`, bare, `_agg`, array scalars
   are called; duplicate pairs; the 3 scalar+table name clashes; metric `_by`). Ask the user.
5. **#333** — parameter_names for all 65 scalars/aggregates (doc-level; a table + one pass
   like RegisterMissingAliases; single description without parameter_types covers all overloads).
6. **#339** — CI: API snapshot (from .planning/research/api-audit) + convention test.

## Per PR
Update test pins, docs/api, CHANGELOG (Changed / breaking), skills; full unittest +
check_doc_snippets; re-run the audit to show the class is gone.
