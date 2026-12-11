# API Design Guide

> Consistent patterns for the Anofox Forecast Extension API

## Overview

The extension provides three API styles for time series operations. This document defines the naming conventions, parameter ordering, and patterns that should be followed for consistency.

**Use this document to:**
- Understand the three-tier API pattern (Scalar, Aggregate, Table Macro)
- Decide which API style to use for your workflow
- Follow consistent naming conventions when extending the API
- Learn when to expose public vs internal functions

## Three-Tier API Pattern

For any time series operation `<operation>`, the API can provide up to three variants:

| API Type | Function Pattern | Use Case |
|----------|------------------|----------|
| **Scalar** | `ts_<operation>(values[], ...)` | Simple array→value computations |
| **Aggregate** | `ts_<operation>_agg(date, value, ...)` | Direct GROUP BY accumulation |
| **Table Macro** | `ts_<operation>_by(source, group, date, value, ...)` | Multi-series table operation |

### When to Implement Each Tier

Not every operation needs all three tiers. Use this decision guide:

| Tier | Implement When | Skip When |
|------|----------------|-----------|
| **Scalar** | Simple metrics (array→number), composable in expressions | Complex output, needs table context |
| **Aggregate** | Natural fit for GROUP BY workflows | Operation is inherently table-level |
| **Table `_by`** | Multi-series operations, clean table output | N/A (always implement for grouped ops) |
| **Table (single)** | Single-series version is useful | Only grouped version makes sense |

### Scalar Functions: Design Guidance

**DO expose public scalars for:**
- Simple metrics: `ts_mae(actual[], forecast[])` → `DOUBLE`
- Composable in SQL expressions: `WHERE ts_mae(a, b) < threshold`
- Conformal prediction workflow (arrays passed between steps)

**DON'T expose public scalars for:**
- Complex structured output (use table macro instead)
- Operations requiring table context (dates, ordering)
- When aggregate provides cleaner syntax

**Internal scalars** (underscore prefix like `_ts_stats`) are implementation details for table macros, not user-facing API.

### When to Use Each (User Perspective)

```sql
-- Setup: results(product_id, date, actual, forecast), 2 groups x 20 daily rows
-- (shared by the SCALAR example below and the later "Scalar Functions" section).
CREATE OR REPLACE TABLE results AS
SELECT
    product_id,
    (DATE '2020-01-01' + INTERVAL (i) DAY) AS date,
    100.0 + product_id * 10.0 + i * 1.5 AS actual,
    100.0 + product_id * 10.0 + i * 1.5 + (i % 3) * 0.2 AS forecast
FROM range(0, 20) t(i)
CROSS JOIN (SELECT unnest([1, 2]) AS product_id);
```

```sql
-- SCALAR: Simple metrics, composable in expressions
SELECT product_id, ts_mae(LIST(actual ORDER BY date), LIST(forecast ORDER BY date)) AS mae
FROM results GROUP BY product_id;

-- AGGREGATE: Complex operations with GROUP BY (avoids LIST() boilerplate)
SELECT product_id, ts_forecast_agg(date, value, 'AutoETS', 12, MAP{}) AS forecast
FROM sales GROUP BY product_id;

-- TABLE MACRO: Cleanest syntax, structured table output
SELECT * FROM ts_forecast_by('sales', product_id, date, value, 'AutoETS', 12, '1d');
```

---

## Naming Conventions

### Function Names

| Type | Pattern | Examples |
|------|---------|----------|
| Scalar | `ts_<operation>` | `ts_stats`, `ts_mae`, `ts_detect_periods` |
| Aggregate | `ts_<operation>_agg` | `ts_forecast_agg`, `ts_features_agg` |
| Table (single) | `ts_<operation>` | `ts_forecast`, `ts_detect_changepoints` |
| Table (multi) | `ts_<operation>_by` | `ts_forecast_by`, `ts_detect_changepoints_by` |

### Dual Registration

All functions are registered with two names for compatibility:
- `ts_<name>` - Short form (recommended)
- `anofox_fcst_ts_<name>` - Prefixed form (for namespacing)

Both forms are identical in functionality.

---

## Parameter Ordering

### Standard Order by API Type

```text
-- Scalar Functions (array-based)
ts_<operation>(values DOUBLE[], ...additional_params)

-- Aggregate Functions
ts_<operation>_agg(date_col TIMESTAMP, value_col DOUBLE, ...additional_params)

-- Table Macro (single series, no grouping)
ts_<operation>(source VARCHAR, date_col COLUMN, value_col COLUMN, ...params)

-- Table Macro (multi-series with grouping)
ts_<operation>_by(source VARCHAR, group_col COLUMN, date_col COLUMN, value_col COLUMN, ...params)
```

### Column Parameter Order

For table macros operating on time series:

1. `source` - Table name (VARCHAR, quoted)
2. `group_col` - Series identifier column (COLUMN, unquoted) - only for `_by` functions
3. `date_col` - Date/timestamp column (COLUMN, unquoted)
4. `value_col` / `target_col` - Value column (COLUMN, unquoted)
5. Operation-specific parameters
6. `params` - MAP or STRUCT for optional configuration

Column parameters must name a column of `source`, not an expression: the macros refer to
`group_col` more than once, so an expression such as `store || '-' || region` fails with
`Binder Error: Referenced column "store" not found`. Build the key in a table first (or
with `ts_combine_keys` for hierarchies) and pass that column:

```sql
CREATE OR REPLACE TABLE sales_keyed AS
SELECT store || '-' || region AS series, day, units
FROM (SELECT 'S1' AS store, 'R1' AS region, DATE '2024-01-01' + i::INT AS day, i::DOUBLE AS units
      FROM range(30) t(i));

SELECT series, length, mean FROM ts_stats('sales_keyed', series, day, units, '1d');
```

### Params Convention

`params` is a STRUCT or a MAP. **STRUCT is the recommended form**: values keep their own
types, so numbers, strings, booleans and lists mix freely.

```sql
SELECT * FROM ts_cv_folds_by('sales', product_id, date, value, 3, 7,
    {'gap': 2, 'clip_horizon': true});
```

A MAP also works, but DuckDB gives every value of a MAP literal **one** type. Strings
everywhere is always safe:

```sql
SELECT * FROM ts_cv_folds_by('sales', product_id, date, value, 3, 7,
    MAP{'gap': '2', 'clip_horizon': 'true'});
```

Mixing numbers and strings in one MAP literal fails before the extension sees it, e.g.
`MAP{'seasonal_period': 7, 'model': 'AAA'}` raises `Could not convert string 'AAA' to INT32`.
Use the STRUCT `{'seasonal_period': 7, 'model': 'AAA'}` instead. Lists are native in a
STRUCT (`{'seasonal_periods': [7, 365]}`) and quoted in a MAP (`MAP{'seasonal_periods': '[7, 365]'}`).

The same forms are accepted by the table macros, the table functions and the aggregates
(`ts_forecast_agg`, `ts_detect_changepoints_agg`). `NULL` or omitting `params` means
"no params".

**DuckDB 2.0+:** the empty STRUCT `{}` means "no params", and `params` may also be a
`VARIANT` (for example options kept in a VARIANT column) or a `MAP(VARCHAR, VARIANT)`.
Unknown keys are rejected the same way for every form.

```sql
-- DuckDB 2.0+
SELECT * FROM ts_cv_folds_by('sales', product_id, date, value, 3, 7, {});
SELECT * FROM ts_cv_folds_by('sales', product_id, date, value, 3, 7,
    {'gap': 2, 'clip_horizon': true}::VARIANT);
```

### Parameterized scripts (variables)

Scripts that repeat the same settings (horizon, frequency, model, seasonal period,
confidence level, CV folds) can keep them in SQL variables, set once at the top.
Every argument accepts them, including the ones fixed at bind time (`confidence_level`
still names `ts_forecast_agg`'s `lower_<pct>` / `upper_<pct>` fields):

```sql
SET VARIABLE horizon = 14;
SET VARIABLE season = 7;
SET VARIABLE conf = 0.8;

SELECT * FROM ts_forecast_by('sales', product_id, date, value, 'HoltWinters',
    getvariable('horizon'), '1d',
    params := {'seasonal_period': getvariable('season'), 'confidence_level': getvariable('conf')});

SELECT * FROM ts_cv_folds_by('sales', product_id, date, value, 3, getvariable('horizon'), MAP{});
```

**DuckDB 2.0+:** `$name` is shorthand for `getvariable('name')`:

```sql
-- DuckDB 2.0+
SET VARIABLE horizon = 14;
SELECT * FROM ts_forecast_by('sales', product_id, date, value, 'SES', $horizon, '1d');
```

---

## API Coverage Matrix

The following table shows which API variants exist for each functionality:

| Functionality | Scalar | Aggregate | Table Macro | Table `_by` |
|---------------|--------|-----------|-------------|-------------|
| **Forecasting** | - | `ts_forecast_agg` | `ts_forecast` | `ts_forecast_by` |
| **Statistics** | `_ts_stats`* | `ts_stats_agg` | `ts_stats` | `ts_stats_by` |
| **Features** | `_ts_features_native`* | `ts_features_agg` | `ts_features_table` | `ts_features_by` |
| **Data Quality** | `_ts_data_quality`* | `ts_data_quality_agg` | `ts_data_quality` | `ts_data_quality_by` |
| **Changepoints** | - | `ts_detect_changepoints_agg` | `ts_detect_changepoints` | `ts_detect_changepoints_by` |
| **Seasonality** | - | `ts_classify_seasonality_agg` | `ts_classify_seasonality` | `ts_classify_seasonality_by` |
| **Period Detection** | `_ts_detect_periods`* | `ts_detect_periods_agg` | `ts_detect_periods` | `ts_detect_periods_by` |
| **Decomposition** | `_ts_mstl_decomposition`* | - | - | `ts_mstl_decomposition_by` |
| **Metrics** | `ts_mae`, `ts_rmse`, ...† | - | - | `ts_mae_by`, `ts_rmse_by`, ...† |
| **Conformal** | `ts_conformal_*`‡ | - | `ts_conformal_calibrate` | `ts_conformal_by`, `ts_conformal_apply_by` |
| **Data Prep** | - | - | - | `ts_fill_gaps_by`, `ts_diff_by`, `ts_drop_*_by`§ |
| **Cross-Val** | - | - | - | `ts_cv_folds_by`, `ts_cv_forecast_by`¶ |

**Legend:** ✓ = exists, - = not applicable

*Internal scalar functions (underscore prefix) - implementation details for table macros
†12 metric functions - see [Evaluation Metrics](09-evaluation-metrics.md)
‡9 conformal scalar functions - see [Conformal Prediction](11-conformal-prediction.md)
§15+ data preparation macros - see [Data Preparation](04-data-preparation.md)
¶8+ cross-validation macros - see [Cross-Validation](08-cross-validation.md)

### API Design Rationale

| Category | Scalar | Aggregate | Table `_by` | Notes |
|----------|--------|-----------|-------------|-------|
| **Metrics** | ✓ Public | - | ✓ | Scalars useful in expressions; `_by` enables per-group metrics |
| **Statistics/Features** | Internal | ✓ | ✓ | Aggregate cleaner than `LIST()` boilerplate |
| **Decomposition** | Internal | - | ✓ | Complex output suits table format |
| **Data Prep** | - | - | ✓ | Requires table context (dates, ordering) |
| **Cross-Val** | - | - | ✓ | Inherently table-level operations |
| **Conformal** | ✓ Public | - | ✓ | Workflow passes arrays; also needs table ops |

---

## Examples by Pattern

### Scalar Functions

Operate on arrays, composable with SQL aggregation:

```sql
-- Compute MAE per product
SELECT
    product_id,
    ts_mae(LIST(actual ORDER BY date), LIST(forecast ORDER BY date)) AS mae
FROM results
GROUP BY product_id;

-- Detect seasonality (internal scalar -- see the API Coverage Matrix above)
SELECT
    product_id,
    (_ts_detect_periods(LIST(value ORDER BY date))).primary_period AS season
FROM sales
GROUP BY product_id;
```

### Aggregate Functions

Accumulate values via GROUP BY:

```sql
-- Forecast per product
SELECT
    product_id,
    ts_forecast_agg(date, value, 'AutoETS', 12, MAP{}) AS forecast
FROM sales
GROUP BY product_id;

-- Extract features per product
SELECT
    product_id,
    ts_features_agg(date, value) AS features
FROM sales
GROUP BY product_id;
```

### Table Macros

Operate on entire tables:

```sql
-- Setup: single_series(date, value), 130 daily rows, trend + period-7 seasonality.
CREATE OR REPLACE TABLE single_series AS
SELECT
    (DATE '2020-01-01' + INTERVAL (i) DAY) AS date,
    100.0 + 0.5 * i + 10.0 * sin(2 * pi() * i / 7.0) AS value
FROM range(0, 130) t(i);
```

```sql
-- Single series forecast (params is a MAP/STRUCT, not a frequency string -- ts_forecast
-- has no frequency parameter; it infers the step from the input dates)
SELECT * FROM ts_forecast('single_series', date, value, 'AutoETS', 12, MAP{});

-- Multi-series forecast
SELECT * FROM ts_forecast_by('sales', product_id, date, value, 'AutoETS', 12, '1d');

-- Statistics per series
SELECT * FROM ts_stats_by('sales', product_id, date, value, '1d');

-- Cross-validation folds (two-step backtest)
SELECT * FROM ts_cv_folds_by('sales', product_id, date, value, 3, 7, MAP{});
```

---

## anofox Integration Contract (#279)

anofox_forecast implements version `1` of the anofox integration contract
(anofox-visualization `docs/plans/integration-contract.md`), shared with anofox-statistics:

- `anofox_contract_version()` returns `'1'`. Whichever anofox extension loads first registers
  it; the others reuse it, so loading several never conflicts.
- Every function this extension registers carries the `duckdb_functions()` tag
  `anofox.family = 'forecast'`.
- Result producers whose output matches a contract schema also carry
  `anofox.contract = '1'` and `anofox.output = '<schema>'`:

| Schema | Producers |
|---|---|
| `prediction` | `ts_forecast_by`, `ts_forecast_exog_by`, `ts_forecast_ensemble_by`, `ts_forecast_panel_by`, `ts_forecast_var_by`, `ts_cv_forecast_by` |
| `test` | `ts_adf_by`, `ts_kpss_by`, `ts_ljung_box_by`, `ts_jarque_bera_by`, `ts_durbin_watson_by` (expand the STRUCT column; it carries `method`, `statistic`, `p_value`) |
| `summary` | `ts_metrics_by` |
| `events` | `ts_detect_changepoints_events_by`, `ts_detect_peaks_long_by` |
| `decomposition` | `ts_mstl_decomposition_long_by`, `ts_detrend_long_by`, `ts_forecast_explain_long_by` |
| `obs` | `ts_forecast_fitted_by` |
| `cv` | `ts_cv_folds_by` |

```sql
SELECT function_name, tags['anofox.output'] AS output
FROM duckdb_functions()
WHERE tags['anofox.contract'] IS NOT NULL AND tags['anofox.family'] = 'forecast';
```

**Key columns.** Every result with one row per series (and date) ends with the contract
keys `id` (series) and `ds` (date), added only when the result does not already have them.
The caller's own column names stay as they were, so `ts_cv_forecast_by` returns both
`day` and `ds` for a date column called `day`, and a forecast joins its backtest with
`USING (id)`. Producers: the `prediction`, `obs`, `events` and `decomposition` producers
above, `ts_detect_changepoints_by`, the conformal functions (`ts_conformal_by`,
`ts_conformal_apply_by`; `ts_conformal_calibrate` gets `id`) and `ts_data_quality` /
`ts_data_quality_by` (`id`). `ts_cv_folds_by` keeps the caller's names only.

```sql
CREATE OR REPLACE TABLE shop AS
SELECT store, DATE '2024-01-01' + i::INT AS day, 10 + 3 * sin(2 * pi() * i / 7) AS units
FROM range(56) t(i), (VALUES ('S1'), ('S2')) v(store);
CREATE OR REPLACE TABLE folds AS SELECT * FROM ts_cv_folds_by('shop', store, day, units, 2, 7);
CREATE OR REPLACE TABLE bt AS SELECT * FROM ts_cv_forecast_by('folds', store, day, units, 'Naive', MAP{});
CREATE OR REPLACE TABLE fc AS SELECT * FROM ts_forecast_by('shop', store, day, units, 'Naive', 7, '1d');
CREATE OR REPLACE TABLE cal AS SELECT * FROM ts_conformal_calibrate('bt', store, y, yhat);

-- the same id / ds keys on the backtest, the forecast and the intervals
SELECT id, ds, yhat, yhat_lower, yhat_upper
FROM ts_conformal_apply_by('fc', store, ds, yhat, 'cal')
ORDER BY id, ds;
```

The conformal outputs are not tagged as `prediction` producers: their first two columns
are still literally named `group_col` / `date_col`.
Each tagged producer's required columns are pinned in `test/sql/correctness/contract.test`.

---

## Return Type Conventions

### Scalar Functions

- Simple metrics: Return `DOUBLE`
- Complex results: Return `STRUCT` with named fields

```text
-- Simple metric
ts_mae(actual[], forecast[]) → DOUBLE

-- Complex result
ts_stats(values[]) → STRUCT(length, mean, std_dev, ...)
ts_detect_periods(values[]) → STRUCT(periods[], confidences[], primary_period, ...)
```

### Aggregate Functions

Always return `STRUCT` with operation-specific fields:

```text
ts_forecast_agg(...) → STRUCT(
    forecast_step[], forecast_timestamp[], yhat[],
    yhat_lower[], yhat_upper[], model_name, ...
)
```

### Table Macros

Return tables with operation-specific columns:

```text
-- ts_forecast_by returns:
| group_col | forecast_step | ds | yhat | yhat_lower | yhat_upper | model_name | level |

-- ts_cv_forecast_by returns:
| fold_id | group_col | date_col | y | split | yhat | yhat_lower | yhat_upper | model_name | level |
```

---

## Frequency Strings

Time-based functions accept frequency strings in two formats:

| Polars Style | DuckDB INTERVAL | Meaning |
|--------------|-----------------|---------|
| `'1d'` | `'1 day'` | Daily |
| `'1h'` | `'1 hour'` | Hourly |
| `'30m'` | `'30 minutes'` | 30 minutes |
| `'1w'` | `'1 week'` | Weekly |
| `'1mo'` | `'1 month'` | Monthly |
| `'1q'` | `'3 months'` | Quarterly |
| `'1y'` | `'1 year'` | Yearly |

Both formats are automatically converted internally.

---

## Adding New Functions

When adding new time series functionality, follow this checklist:

1. **Naming**: Use `ts_<operation>` pattern
2. **Register both names**: `ts_*` and `anofox_fcst_ts_*`
3. **Parameter order**: Follow standard column ordering
4. **Choose appropriate tiers** (see decision guide below)
5. **Return types**: Use STRUCT for complex results
6. **Document**: Add to appropriate `docs/api/*.md` file

### Tier Selection Guide

```
Is output simple (array → number)?
├─ YES → Implement PUBLIC SCALAR (ts_<op>)
│        Example: ts_mae, ts_rmse
└─ NO → Is it a grouped/multi-series operation?
        ├─ YES → Implement TABLE MACRO _BY (ts_<op>_by)
        │        Also consider: Aggregate if GROUP BY natural
        └─ NO → Implement TABLE MACRO (ts_<op>)

Does it need internal array processing for table macros?
├─ YES → Implement INTERNAL SCALAR (_ts_<op>)
│        Keep hidden from users (underscore prefix)
└─ NO → Skip scalar tier
```

### Examples by Category

| New Function Type | Implement | Skip |
|-------------------|-----------|------|
| Simple metric | Scalar, Table `_by` | Aggregate (scalar suffices) |
| Complex analysis | Aggregate, Table `_by` | Public scalar |
| Data transformation | Table `_by` only | Scalar, Aggregate |
| Table-level operation | Table `_by` only | Scalar, Aggregate |

---

*See also: [API Reference](../API_REFERENCE.md)*
