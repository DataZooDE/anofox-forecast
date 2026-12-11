import json, collections, re, sys
A=sys.argv[1]; d=json.load(open(A+'/audit.json'))
oc, mp = d['outcols'], d['macro_params']
def cls_group(cols):
    names=[c[0] for c in cols]
    for k in ('store','id','unique_id','group_col','variable'):
        if k in names: return k if k!='store' else 'caller'
    return '-'
def cls_date(cols):
    names=[c[0] for c in cols]
    for k in ('day','ds','date','date_col','forecast_timestamp','timestamp'):
        if k in names: return {'day':'caller'}.get(k,k)
    return '-'
def cls_value(cols):
    names=[c[0] for c in cols]
    out=[]
    for k,lab in (('units','caller'),('y','y'),('filled_value','filled_value'),('diff_value','diff_value'),('value','value'),('spotty','caller'),('promo','caller'),('actual','actual')):
        if k in names: out.append(lab)
    return ','.join(dict.fromkeys(out)) or '-'
def fc_names(cols):
    names=[c[0] for c in cols]
    return [n for n in names if n in ('yhat','yhat_lower','yhat_upper','point','lower','upper','point_forecasts','lower_bounds','upper_bounds','forecast_value','point_forecast','level')]
print("## A. key columns in outputs (input: store, day, units)")
tab=collections.defaultdict(list)
for n,v in sorted(oc.items()):
    if 'columns' not in v: continue
    g,dt,val=cls_group(v['columns']),cls_date(v['columns']),cls_value(v['columns'])
    tab[(g,dt)].append(n)
    print(f"{n:36s} group={g:10s} date={dt:18s} value={val:22s} fc={fc_names(v['columns'])}")
print("\n## A-summary (group, date) -> count")
for k,v in sorted(tab.items(), key=lambda x:-len(x[1])): print(k, len(v))
print("\n## B. parameter names")
first=collections.Counter(); grp=collections.Counter(); date=collections.Counter(); val=collections.Counter()
paramsarg=collections.Counter(); 
for n,p in sorted(mp.items()):
    pos=p['positional']; named=[x['name'] for x in p['named']]
    first[pos[0] if pos else '-']+=1
    for x in pos+named:
        if x.endswith('_col') and x not in ('group_col','date_col','unique_id_col'): val[x]+=1
        if x in ('group_col','unique_id_col'): grp[x]+=1
        if x in ('date_col',): date[x]+=1
    if 'params' in pos: paramsarg['params positional']+=1
    elif 'params' in named: paramsarg['params named (default '+[x['default'] for x in p['named'] if x['name']=='params'][0]+')']+=1
    else: paramsarg['no params']+=1
print('first param:',dict(first)); print('group param:',dict(grp)); print('value-ish params:',dict(val)); print('params arg:',dict(paramsarg))
print("\n## B2. method/horizon/frequency order")
for n,p in sorted(mp.items()):
    allp=p['positional']+[x['name'] for x in p['named']]
    keys=[x for x in allp if x in ('method','horizon','frequency','members')]
    if keys: print(f"{n:34s} {keys}  named={[x['name']+'='+x['default'] for x in p['named'] if x['name'] in ('method','horizon','frequency')]}")
print("\n## C. naming")
names=d['names']; types=d['types']
suff=collections.Counter()
for n in names:
    m=re.search(r'_(by|agg|long_by|events_by|summary|table|list)$',n); suff[m.group(1) if m else 'none']+=1
print('suffix:',dict(suff))
print('multi-type names:',{n:t for n,t in types.items() if len(t)>1})
by_nogroup=[n for n,p in mp.items() if n.endswith('_by') and not set(p['positional'])&{'group_col','unique_id_col'}]
grp_noby=[n for n,p in mp.items() if not n.endswith('_by') and set(p['positional'])&{'group_col','unique_id_col'}]
print('_by without group param:',sorted(by_nogroup)); print('group param without _by:',sorted(grp_noby))
pairs=[(n,n+'_by') for n in names if n+'_by' in names]
print('X and X_by both exist:',pairs)
print('no alias:',d['no_alias'])
print('tag polluted (sample):',d['tag_polluted'][:12],'... total',len(d['tag_polluted']))
print("\n## D. forecast-like return structs")
for n,r in d['returns'].items():
    if any(k in ' '.join(r) for k in ('point','forecast','lower','yhat')):
        print(n, [re.findall(r'(\w+) (?:DOUBLE|INTEGER|TIMESTAMP|VARCHAR|BIGINT)\b', x)[:12] for x in r][:1])
