# Period detection

## Methods (`MAP{'method': …}`)

| Method | Algorithm | For |
|---|---|---|
| `'fft'` (default) | periodogram of the linearly detrended series; never returns n or ≥ n/2 | clean signals, fast |
| `'acf'` | smallest significant local maximum of the autocorrelation, lag ≥ 2 | noisy, cyclical |
| `'autoperiod'` | FFT candidates validated by ACF | general purpose, robust |
| `'cfd_autoperiod'` | autoperiod on clipped first differences | robust variant of autoperiod |
| `'aic'` | AIC over candidate periods | model-selection style |
| `'lomb_scargle'` | Lomb-Scargle periodogram | irregular sampling |
| `'sazed'` | SAZED ensemble | parameter-free ensemble |
| `'stl'` | STL strength over candidates | trend + season |
| `'ssa'` | singular spectrum analysis | several components |
| `'matrix_profile'` | matrix profile motifs | repeated shapes |
| `'instantaneous'` | instantaneous frequency | period changing over time |
| `'auto'` | picks a method | unknown data |
| `'multi'` | multi-period detection | several seasonalities |

## Other forms

- `ts_detect_periods_long_by(source, group_col, date_col, value_col, params := MAP{})` → one row per candidate: `<group_col>, rank, period, confidence, strength, amplitude, phase, iteration, matches_expected, matched_expected_period, match_deviation, is_primary, method`.
- `ts_detect_periods_agg(ts, value [, method])` — aggregate, same STRUCT as the `_by` row:

```sql
SELECT product_id, ts_detect_periods_agg(ds, y, 'fft').primary_period AS sp
FROM sales GROUP BY product_id;
```

- `ts_detect_multiple_periods(LIST(y ORDER BY ds) [, max_periods [, min_confidence, min_strength]])` — the multi-period detector over an array:

```sql
SELECT product_id, (mp).primary_period, (mp).n_periods, unnest((mp).periods).period AS period
FROM (SELECT product_id, ts_detect_multiple_periods(LIST(y ORDER BY ds)) AS mp
      FROM sales GROUP BY product_id);
```

- Single-method array functions over `LIST(y ORDER BY ds)`: `ts_estimate_period_fft`, `ts_estimate_period_acf`, `ts_autoperiod`, `ts_cfd_autoperiod`, `ts_aic_period`, `ts_lomb_scargle`, `ts_ssa_period`, `ts_stl_period`, `ts_sazed_period`, `ts_matrix_profile_period`, `ts_instantaneous_period`.

Always `ORDER BY` inside `LIST(...)`.
