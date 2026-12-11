#!/usr/bin/env python3
"""API consistency audit for anofox_forecast. Writes audit.json to DIR.

Usage (from the repo root, with build/release/duckdb built):
  1. inventory.csv:
     build/release/duckdb -c "COPY (SELECT function_name AS name, function_type AS type,
       starts_with(function_name, '_') AS internal, array_to_string(parameters, ', ') AS params,
       array_to_string(parameter_types, ', ') AS param_types, return_type,
       list_aggregate(categories, 'string_agg', ',') AS categories, coalesce(description, '') AS description
       FROM duckdb_functions() WHERE tags['anofox.family'] = 'forecast'
       AND function_name NOT LIKE 'anofox_fcst_%' ORDER BY internal, type, name) TO 'DIR/inventory.csv' (HEADER)"
  2. python3 DIR/audit.py DIR      (needs DIR/calls.py: fixtures + one call per group macro)
  3. python3 DIR/analyze.py DIR > DIR/analysis.txt
"""
import csv, json, re, subprocess, collections, sys
A = sys.argv[1]
B = 'build/release/duckdb'
ns = {}
exec(open(A + '/calls.py').read().split('def run')[0], ns)
CALLS, SETUP = ns['CALLS'], ns['SETUP']

def q(sql):
    p = subprocess.run([B, '-no-agent', '-bail', ':memory:'], input=SETUP + '.mode jsonlines\n' + sql, capture_output=True, text=True, timeout=600)
    if p.returncode: return None, [l for l in (p.stderr + p.stdout).splitlines() if 'Error' in l][:1]
    return [json.loads(l) for l in p.stdout.splitlines() if l.startswith('{')], None

# ---- 1. inventory (public only)
inv = [r for r in csv.DictReader(open(A + '/inventory.csv'))
       if r['internal'] == 'false' and (r['name'].startswith('ts_') or r['name'].startswith('anofox_'))]
names = sorted({r['name'] for r in inv})
types = collections.defaultdict(set)
for r in inv: types[r['name']].add(r['type'])

# ---- 2. macro parameters from source: positional vs named (with defaults)
src = open('src/macros/ts_macros.cpp').read()
macro_params = {}
for m in re.finditer(r'\{"(ts_[a-z0-9_]+)",\s*\{([^}]*)\},\s*\{(.*?)\{nullptr, nullptr\}\}', src, re.S):
    pos = [x.strip().strip('"') for x in m.group(2).split(',') if x.strip() and x.strip() != 'nullptr']
    named = re.findall(r'\{"([a-z_0-9]+)",\s*"((?:[^"\\]|\\.)*)"\}', m.group(3))
    macro_params[m.group(1)] = {'positional': pos, 'named': [{'name': n, 'default': d} for n, d in named]}

# ---- 3. output columns with non-contract input names (store, day, units)
outcols = {}
for n, c in CALLS.items():
    rows, err = q(f"SELECT column_name, column_type FROM (DESCRIBE SELECT * FROM {c.format(T='', G='store', CAL='cal_plain')});")
    outcols[n] = {'error': err} if err else {'columns': [[r['column_name'], r['column_type']] for r in rows]}
extra = {
 'ts_forecast': "ts_forecast('s1', day, units, 'Naive', 3, MAP{})",
 'ts_forecast_exog': "ts_forecast_exog('s1', day, units, ['promo'], 'f1', day, ['promo'], 'AutoETS', 7, MAP{})",
 'ts_forecast_var_by': "ts_forecast_var_by('v1', 'day', ['units', 'promo'], 3, '1d')",
 'ts_detect_changepoints': "ts_detect_changepoints('s1', day, units, MAP{})",
 'ts_detect_periods': "ts_detect_periods('s1', day, units, MAP{})",
 'ts_detect_peaks': "ts_detect_peaks('s1', day, units, MAP{})",
 'ts_classify_seasonality': "ts_classify_seasonality('s1', day, units, 7.0)",
 'ts_analyze_peak_timing': "ts_analyze_peak_timing('s1', day, units, 7.0, MAP{})",
 'ts_features_table': "ts_features_table('s1', day, units)",
 'ts_metrics_by': "ts_metrics_by((SELECT store, day, units, units + 1 AS fc FROM d), 'day', 'units', 'fc')",
 'ts_mae_by': "ts_mae_by((SELECT store, day, units, units + 1 AS fc FROM d), day, units, fc)",
 'ts_stats_summary': "ts_stats_summary('st')",
 'ts_quality_report': "ts_quality_report('st', 30)",
}
pre = """CREATE TABLE s1 AS SELECT day, units, promo FROM d WHERE store = 'S1';
CREATE TABLE f1 AS SELECT day, promo FROM fut WHERE store = 'S1';
CREATE TABLE v1 AS SELECT day, units, promo FROM d WHERE store = 'S1';
CREATE TABLE st AS SELECT * FROM ts_stats('d', store, day, units, '1d');
"""
for n, c in extra.items():
    rows, err = q(pre + f"SELECT column_name, column_type FROM (DESCRIBE SELECT * FROM {c});")
    outcols[n] = {'error': err} if err else {'columns': [[r['column_name'], r['column_type']] for r in rows]}

# ---- 4. scalar / aggregate return struct field names
rets = {}
for r in inv:
    if r['type'] in ('scalar', 'aggregate'):
        rets.setdefault(r['name'], set()).add(r['return_type'])
rets = {k: sorted(v) for k, v in rets.items()}

# ---- 5. tag pollution: non-ts functions tagged as ours
rows, _ = q("SELECT DISTINCT function_name FROM duckdb_functions() WHERE tags['anofox.family'] = 'forecast' AND function_name NOT LIKE 'ts\\_%' ESCAPE '\\' AND function_name NOT LIKE 'anofox\\_%' ESCAPE '\\' AND function_name NOT LIKE '\\_%' ESCAPE '\\' ORDER BY 1;")
polluted = [r['function_name'] for r in rows]

# ---- 6. missing anofox_fcst_ aliases
rows, _ = q("SELECT DISTINCT function_name FROM duckdb_functions() WHERE function_name LIKE 'ts\\_%' ESCAPE '\\' AND 'anofox_fcst_' || function_name NOT IN (SELECT function_name FROM duckdb_functions()) ORDER BY 1;")
no_alias = [r['function_name'] for r in rows]

json.dump({'names': names, 'types': {k: sorted(v) for k, v in types.items()}, 'macro_params': macro_params,
           'outcols': outcols, 'returns': rets, 'tag_polluted': polluted, 'no_alias': no_alias},
          open(A + '/audit.json', 'w'), indent=1)
print(len(names), 'public names;', len(macro_params), 'macros parsed;', len(outcols), 'outputs;', len(polluted), 'polluted;', len(no_alias), 'no alias')
print('errors:', {k: v['error'] for k, v in outcols.items() if 'error' in v})
