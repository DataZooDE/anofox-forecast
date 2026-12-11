#!/usr/bin/env python3
"""Call every group-taking macro with a plain column, an expression and a materialised key.
Usage: exprgrp.py [name ...]   Prints one line per macro: BASE / EXPR / EQUAL status."""
import subprocess, sys
B = 'build/release/duckdb'
SETUP = r"""
LOAD json;
CREATE TABLE d AS SELECT 'S'||s AS store, 'R' AS region, DATE '2025-01-01'+i::INT AS day,
  50+10*s+0.1*i+8*sin(2*pi()*i/7)+((i*7+s*13)%11-5)*0.8 AS units,
  (i%10<2)::DOUBLE AS promo, CASE WHEN i%9=4 THEN NULL ELSE i%3 END::DOUBLE AS spotty
FROM range(60) t(i), range(1,4) u(s);
CREATE TABLE dk AS SELECT store||'-'||region AS series, * FROM d;
CREATE TABLE fut AS SELECT 'S'||s AS store, 'R' AS region, DATE '2025-01-01'+(60+i)::INT AS day, (i%10<2)::DOUBLE AS promo FROM range(7) t(i), range(1,4) u(s);
CREATE TABLE futk AS SELECT store||'-'||region AS series, * FROM fut;
CREATE TABLE folds AS SELECT f.*, 'R' AS region FROM ts_cv_folds_by('d', store, day, units, 2, 7, MAP{}) f;
CREATE TABLE foldsk AS SELECT store||'-'||region AS series, * FROM folds;
CREATE TABLE cvr AS SELECT c.*, 'R' AS region FROM ts_cv_forecast_by('folds', store, day, units, 'Naive', MAP{}) c;
CREATE TABLE cvrk AS SELECT store||'-'||region AS series, * FROM cvr;
CREATE TABLE fcr AS SELECT f.*, 'R' AS region FROM ts_forecast_by('d', store, day, units, 'Naive', 7, '1d') f;
CREATE TABLE fcrk AS SELECT store||'-'||region AS series, * FROM fcr;
CREATE TABLE cal_plain AS SELECT * FROM ts_conformal_calibrate('cvr', store, y, yhat);
CREATE TABLE cal_key AS SELECT * FROM ts_conformal_calibrate('cvrk', series, y, yhat);
CREATE TABLE ivr AS SELECT store, region, ds, yhat - 1 AS lo, yhat + 1 AS up FROM fcr;
CREATE TABLE ivrk AS SELECT store||'-'||region AS series, * FROM ivr;
"""
# {T} = table suffix ('' plain/expr, 'k' keyed), {G} = group argument, {CAL} calibration table
CALLS = {
 'ts_adf_by': "ts_adf_by('d{T}', {G}, day, units)",
 'ts_analyze_peak_timing_by': "ts_analyze_peak_timing_by('d{T}', {G}, day, units, 7.0, MAP{{}})",
 'ts_auto_ensemble_inspect_by': "ts_auto_ensemble_inspect_by('d{T}', {G}, day, units, top_k := 2)",
 'ts_classify_seasonality_by': "ts_classify_seasonality_by('d{T}', {G}, day, units, 7.0)",
 'ts_conformal_apply_by': "ts_conformal_apply_by('fcr{T}', {G}, ds, yhat, '{CAL}')",
 'ts_conformal_by': "ts_conformal_by('cvr{T}', {G}, day, y, yhat, yhat)",
 'ts_conformal_calibrate': "ts_conformal_calibrate('cvr{T}', {G}, y, yhat)",
 'ts_cv_folds_by': "ts_cv_folds_by('d{T}', {G}, day, units, 2, 7, MAP{{}})",
 'ts_cv_forecast_by': "ts_cv_forecast_by('folds{T}', {G}, day, units, 'Naive', MAP{{}})",
 'ts_cv_hydrate_by': "ts_cv_hydrate_by('folds{T}', 'd{T}', {G}, day, ['promo'])",
 'ts_cv_split_by': "ts_cv_split_by('d{T}', {G}, day, units, [DATE '2025-02-10', DATE '2025-02-17'], 5, MAP{{}})",
 'ts_cv_split_folds_by': "ts_cv_split_folds_by('d{T}', {G}, day, [DATE '2025-02-10', DATE '2025-02-17'], 5, '1d', MAP{{}})",
 'ts_cv_split_index_by': "ts_cv_split_index_by('d{T}', {G}, day, [DATE '2025-02-10', DATE '2025-02-17'], 5, '1d', MAP{{}})",
 'ts_data_quality': "ts_data_quality('d{T}', {G}, day, units, 14, '1d')",
 'ts_data_quality_by': "ts_data_quality_by('d{T}', {G}, day, units, 14, '1d')",
 'ts_data_quality_summary': "ts_data_quality_summary('d{T}', {G}, day, units, 14)",
 'ts_detect_changepoints_by': "ts_detect_changepoints_by('d{T}', {G}, day, units, MAP{{}})",
 'ts_detect_changepoints_events_by': "ts_detect_changepoints_events_by('d{T}', {G}, day, units)",
 'ts_detect_peaks_by': "ts_detect_peaks_by('d{T}', {G}, day, units, MAP{{}})",
 'ts_detect_peaks_long_by': "ts_detect_peaks_long_by('d{T}', {G}, day, units)",
 'ts_detect_periods_by': "ts_detect_periods_by('d{T}', {G}, day, units, MAP{{}})",
 'ts_detect_periods_long_by': "ts_detect_periods_long_by('d{T}', {G}, day, units)",
 'ts_detrend_by': "ts_detrend_by('d{T}', {G}, day, units, 'linear')",
 'ts_detrend_long_by': "ts_detrend_long_by('d{T}', {G}, day, units)",
 'ts_diff_by': "ts_diff_by('d{T}', {G}, day, units, 1)",
 'ts_drop_constant_by': "ts_drop_constant_by('d{T}', {G}, units)",
 'ts_drop_edge_zeros_by': "ts_drop_edge_zeros_by('d{T}', {G}, day, spotty)",
 'ts_drop_gappy_by': "ts_drop_gappy_by('d{T}', {G}, spotty, 0.5)",
 'ts_drop_leading_zeros_by': "ts_drop_leading_zeros_by('d{T}', {G}, day, spotty)",
 'ts_drop_short_by': "ts_drop_short_by('d{T}', {G}, 30)",
 'ts_drop_trailing_zeros_by': "ts_drop_trailing_zeros_by('d{T}', {G}, day, spotty)",
 'ts_drop_zeros_by': "ts_drop_zeros_by('d{T}', {G}, spotty)",
 'ts_durbin_watson_by': "ts_durbin_watson_by('d{T}', {G}, day, units)",
 'ts_ensemble_inspect_by': "ts_ensemble_inspect_by('d{T}', {G}, day, units, ['Naive', 'SES'])",
 'ts_features_by': "ts_features_by('d{T}', {G}, day, units)",
 'ts_fill_forward_by': "ts_fill_forward_by('d{T}', {G}, day, units, DATE '2025-03-10', '1d')",
 'ts_fill_gaps_by': "ts_fill_gaps_by('d{T}', {G}, day, spotty, '1d')",
 'ts_fill_nulls_backward_by': "ts_fill_nulls_backward_by('d{T}', {G}, day, spotty)",
 'ts_fill_nulls_const_by': "ts_fill_nulls_const_by('d{T}', {G}, day, spotty, 0)",
 'ts_fill_nulls_forward_by': "ts_fill_nulls_forward_by('d{T}', {G}, day, spotty)",
 'ts_fill_nulls_mean_by': "ts_fill_nulls_mean_by('d{T}', {G}, day, spotty)",
 'ts_fill_unknown_by': "ts_fill_unknown_by('d{T}', {G}, day, promo, DATE '2025-02-15', MAP{{}})",
 'ts_forecast_by': "ts_forecast_by('d{T}', {G}, day, units, 'Naive', 3, '1d')",
 'ts_forecast_ensemble_by': "ts_forecast_ensemble_by('d{T}', {G}, day, units, ['Naive', 'SES'], 3, '1d')",
 'ts_forecast_exog_by': "ts_forecast_exog_by('d{T}', {G}, day, units, ['promo'], 'fut{T}', day, ['promo'], '1d', 'AutoETS', 7, MAP{{}})",
 'ts_forecast_explain_by': "ts_forecast_explain_by('d{T}', {G}, day, units, 'ETS', 3, MAP{{'model': 'AAN'}})",
 'ts_forecast_explain_long_by': "ts_forecast_explain_long_by('d{T}', {G}, day, units, 'ETS', 3, '1d', params := MAP{{'model': 'AAN'}})",
 'ts_forecast_fitted_by': "ts_forecast_fitted_by('d{T}', {G}, day, units, 'Naive')",
 'ts_forecast_inspect_by': "ts_forecast_inspect_by('d{T}', {G}, day, units, 'AutoETS')",
 'ts_forecast_panel_by': "ts_forecast_panel_by('d{T}', {G}, day, units, 'GlobalTheta', 3, '1d')",
 'ts_interval_width_by': "ts_interval_width_by('ivr{T}', {G}, ds, lo, up)",
 'ts_jarque_bera_by': "ts_jarque_bera_by('d{T}', {G}, day, units)",
 'ts_kpss_by': "ts_kpss_by('d{T}', {G}, day, units)",
 'ts_ljung_box_by': "ts_ljung_box_by('d{T}', {G}, day, units)",
 'ts_mark_unknown_by': "ts_mark_unknown_by('d{T}', {G}, day, DATE '2025-02-15')",
 'ts_mstl_decomposition_by': "ts_mstl_decomposition_by('d{T}', {G}, day, units, MAP{{'seasonal_periods': '[7]'}})",
 'ts_mstl_decomposition_long_by': "ts_mstl_decomposition_long_by('d{T}', {G}, day, units, MAP{{'seasonal_periods': '[7]'}})",
 'ts_residual_diagnostics_by': "ts_residual_diagnostics_by('d{T}', {G}, day, units)",
 'ts_stationarity_by': "ts_stationarity_by('d{T}', {G}, day, units)",
 'ts_stats': "ts_stats('d{T}', {G}, day, units, '1d')",
 'ts_stats_by': "ts_stats_by('d{T}', {G}, day, units, '1d')",
 'ts_validate_timestamps_by': "ts_validate_timestamps_by('d{T}', {G}, day, [DATE '2025-01-05', DATE '2025-12-31'])",
 'ts_validate_timestamps_summary_by': "ts_validate_timestamps_summary_by('d{T}', {G}, day, [DATE '2025-01-05', DATE '2025-12-31'])",
}
EXPR = "store || '-' || region"

def run(sql):
    p = subprocess.run([B, '-no-agent', '-csv', '-bail', ':memory:'], input=SETUP + sql, capture_output=True, text=True, timeout=600)
    err = [l for l in (p.stdout + p.stderr).splitlines() if 'Error' in l]
    return p.returncode == 0, (err[0][:140] if err else ''), p.stdout

names = sys.argv[1:] or list(CALLS)
bad = 0
for n in names:
    c = CALLS[n]
    base = c.format(T='', G='store', CAL='cal_plain')
    expr = c.format(T='', G=EXPR, CAL='cal_key')
    key = c.format(T='k', G='series', CAL='cal_key')
    ok_b, e_b, _ = run(f"SELECT count(*) FROM {base};")
    ok_e, e_e, _ = run(f"SELECT count(*) FROM {expr};")
    status = 'BASE-FAIL ' + e_b if not ok_b else ('EXPR-FAIL ' + e_e if not ok_e else '')
    if not status:
        # same rows, by position (names differ: expression text vs `series`); ignore
        # columns that echo the source row (keyed table has an extra `series` column)
        q = f"""CREATE TEMP TABLE a AS SELECT * FROM {expr};
CREATE TEMP TABLE b0 AS SELECT * FROM {key};
CREATE TEMP TABLE b AS SELECT * EXCLUDE (series) FROM b0;
SELECT (SELECT count(*) FROM a), (SELECT count(*) FROM b),
       (SELECT count(*) FROM (SELECT * FROM a EXCEPT ALL SELECT * FROM b)) ;"""
        q2 = q.replace('CREATE TEMP TABLE b AS SELECT * EXCLUDE (series) FROM b0;', 'CREATE TEMP TABLE b AS SELECT * FROM b0;')
        ok, e, out = run(q2)
        if not ok:
            ok, e, out = run(q)
        if not ok:
            status = 'CMP-ERR ' + e
        else:
            na, nb, diff = out.strip().splitlines()[-1].split(',')
            status = 'OK' if (na == nb and diff == '0') else f'DIFF rows {na}/{nb} differing {diff}'
    if status != 'OK':
        bad += 1
    print(f'{n:36s} {status}', flush=True)
print(f'-- {len(names) - bad}/{len(names)} OK')
