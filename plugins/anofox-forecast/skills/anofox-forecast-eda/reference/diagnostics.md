# Diagnostic tests

Each test exists as an array function over `LIST(value ORDER BY date)` and as a `_by` macro `(source, group_col, date_col, value_col, …)` returning the group column and one STRUCT. Name the STRUCT with an alias (`AS t(series_id, lb)`) or use the default name (`adf`, `kpss`, `stationarity`). Every single-test STRUCT has `method`, `statistic`, `p_value`, so expanded rows can be stacked with `UNION ALL BY NAME`.

## Stationarity

`regression := 'c'` (default, constant mean) or `'ct'` (constant + linear trend) on `ts_adf`, `ts_kpss`, `ts_stationarity` and their `_by` forms.

**ADF** — H0: unit root. p < 0.05 → stationary. Lags chosen by AIC up to `max_lags` (default ⌊(n−1)^(1/3)⌋, `-1` = auto). Fields: `statistic`, `p_value`, `lags`, `is_stationary`, `cv_1pct`, `cv_5pct`, `cv_10pct`.

```sql
SELECT product_id, (adf).statistic, (adf).p_value, (adf).lags, (adf).is_stationary
FROM ts_adf_by('sales_data', product_id, ds, y);

SELECT ts_adf(LIST(y ORDER BY ds), -1, 'ct') AS adf FROM sales_data WHERE product_id = 'SKU_002';
```

**KPSS** — H0: stationary (the opposite direction). p > 0.05 → stationary. p-values are bounded to [0.01, 0.10].

```sql
SELECT product_id, (kpss).statistic, (kpss).p_value, (kpss).is_stationary
FROM ts_kpss_by('sales_data', product_id, ds, y);
```

## Residuals

**Ljung-Box** — H0: no autocorrelation. p < 0.05 → the model leaves structure. For residuals of a model with estimated parameters (ARMA(p, q): p + q) pass `fitted_params`, so `df = lags - fitted_params` (matches R `Box.test(fitdf =)`); `fitted_params` ≥ lags is an error.

```sql
SELECT series_id, (lb).statistic, (lb).df, (lb).p_value
FROM ts_ljung_box_by('resids', series_id, ds, e, lags := 10, fitted_params := 1) AS t(series_id, lb);
```

**Durbin-Watson** — near 2 no lag-1 autocorrelation, < 2 positive, > 2 negative. Fields `statistic`, `interpretation`, `p_value` (normal approximation, R `lmtest::dwtest(exact = FALSE)`).

**Jarque-Bera** — H0: normal. Fields `statistic`, `p_value`, `skewness`, `excess_kurtosis`.

```sql
SELECT series_id, (dw).statistic, (dw).interpretation, (jb).p_value AS jb_p
FROM ts_durbin_watson_by('resids', series_id, ds, e) AS a(series_id, dw)
JOIN ts_jarque_bera_by('resids', series_id, ds, e) AS b(series_id, jb) USING (series_id);
```

**Combined** — `ts_residual_diagnostics_by` → `lb_p_value`, `dw_interpretation`, `adequate`, and the other component fields.

Find every function producing these standard output shapes: `SELECT function_name, tags['anofox.output'] FROM duckdb_functions() WHERE tags['anofox.contract'] IS NOT NULL`.
