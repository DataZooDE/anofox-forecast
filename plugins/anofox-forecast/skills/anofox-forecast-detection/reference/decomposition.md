# Decomposition and detrending

## `ts_mstl_decomposition_by`

`ts_mstl_decomposition_by(source, group_col, date_col, value_col, params)` → one row per group: `<group_col>, trend DOUBLE[], seasonal DOUBLE[][], remainder DOUBLE[], periods`. Matches R `forecast::mstl`.

- `seasonal_periods` (alias `periods`): `'[7, 365]'` in a MAP or `[7, 365]` in a STRUCT. Periods needing ≥ n/2 points are dropped (as in R); the rest are sorted ascending and de-duplicated, so `[28, 7]` gives `periods = [7, 28]` with `seasonal[1]` for 7.
- Without `seasonal_periods`, or when every period is dropped, the trend is R's `supsmu` and `seasonal` / `periods` are empty.
- There are no `seasonal_1` / `seasonal_2` columns; index `seasonal`.

```sql
SELECT product_id, periods, len(trend) AS n
FROM ts_mstl_decomposition_by('sales', product_id, ds, y, MAP{'seasonal_periods': '[7]'});
```

`ts_mstl_decomposition_long_by(source, group_col, date_col, value_col, params := MAP{})` → `<group_col>, <date_col>, component, value` with `observed`, `trend`, `seasonal_<period>`, `remainder`.

## `ts_decompose_seasonal` — one array

`ts_decompose_seasonal(values DOUBLE[], period DOUBLE [, method])` → `STRUCT(trend, seasonal, remainder, period, method)`.

| `method` | Model |
|---|---|
| `'additive'` (`'add'`, default) | LOESS trend + 3-harmonic Fourier seasonal; data = trend + seasonal + remainder |
| `'multiplicative'` (`'mult'`, `'mul'`) | same, data = trend × seasonal × remainder |
| `'classical_additive'` (`'classical'`) | R `stats::decompose`: centred moving-average trend |
| `'classical_multiplicative'` | same, multiplicative; every value must be > 0 |

Classical methods need an integer period ≥ 2; their `trend` / `remainder` are `NaN` (test with `isnan`, not `IS NULL`) at the `floor(period/2)` points at each end, like R's `NA`.

```sql
SELECT (ts_decompose_seasonal(LIST(y ORDER BY ds), 7, 'classical')).seasonal[1:7] AS one_cycle
FROM sales WHERE product_id = 1;
```

## Detrending

`ts_detrend_by(source, group_col, date_col, value_col, method)` per group; `ts_detrend(values [, method])` → `STRUCT(trend, detrended, method, coefficients, rss, n_params)` for one array (coefficients in ascending powers of the 0-based index).

`method`: `'linear'`, `'quadratic'` (`'polynomial'`, `'poly'`), `'cubic'`, `'diff'` (`'diff1'`, `'difference'`), `'diff2'`, `'loess'` (`'lowess'`), `'auto'` (default: AIC choice among linear, quadratic, cubic, loess). `'loess'` and `'auto'` are O(n²); use a polynomial on long series. Any other name is an error listing the valid ones.

`ts_detrend_long_by(source, group_col, date_col, value_col, method := 'auto')` → `<group_col>, <date_col>, component` (`observed`, `trend`, `detrended`), `value`, `method`.

```sql
SELECT * FROM ts_detrend_by('sales', product_id, ds, y, 'linear') LIMIT 5;
```
