# Feature extraction

`ts_features_by(source, group_col, date_col, value_col)` → the group column and 117 feature columns. Every feature matches tsfresh 0.21.2 (or numpy / scipy where tsfresh has none) or has a documented deviation: `docs/api/21-feature-reference.md`.

```sql
-- find features by name
SELECT column_name, feature_name, parameter_suffix FROM ts_features_list() WHERE feature_name LIKE '%autocorr%';

-- aggregate form, pick fields
SELECT product_id, ts_features_agg(ds, y).mean AS mean, ts_features_agg(ds, y).autocorrelation_lag1 AS ac1
FROM sales GROUP BY product_id;
```

- `ts_features_by` / `ts_features_table` take no configuration. A configuration goes into `ts_features_agg(ds, y, feature_names, overrides)`, built from JSON or CSV with `ts_features_config_from_json` / `ts_features_config_from_csv`; `ts_features_config_template()` returns a starting row. The feature list of the configuration does not currently narrow the result: all 117 come back, so select the fields you need.
- `ts_features` is the array form.
- `NULL` handling is the same on all forms: leading/trailing `NULL`s trimmed, an interior `NULL` is an error naming its position, an all-`NULL` series gives `NULL`.

```sql
SELECT product_id,
       ts_features_agg(ds, y,
           (ts_features_config_from_csv('mean,std,skewness')).feature_names,
           (ts_features_config_from_csv('mean,std,skewness')).overrides).skewness AS skewness
FROM sales GROUP BY product_id;
```
