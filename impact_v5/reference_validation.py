"""Validation shared by structured edits and import previews."""
import math, json
from fastapi import HTTPException

PROPORTIONS={'comparison_pregnancy_rate','abortion_share','unsafe_abortion_share','effectiveness','wastage_rate','pbi_deaths_per_birth'}
SERIES={'continuation','annual_survival'}
def validate(data, mapping):
    def fail(msg): raise HTTPException(422,msg)
    scope=data.get('scope'); items=data.get('data')
    if scope not in {'global','country','method'}: fail('Invalid scope')
    if not isinstance(items,list) or not 1<=len(items)<=2000: fail('Provide 1 to 2000 rows')
    if not str(data.get('profile_name') or '').strip(): fail('Profile name required')
    if scope=='country' and not str(data.get('country') or '').strip(): fail('Country required')
    if scope=='global' and data.get('country'): fail('Global profile must not specify country')
    seen=set()
    for i,r in enumerate(items,1):
        if not isinstance(r,dict): fail(f'Row {i}: invalid record')
        k=r.get('key'); method=str(r.get('method_name') or '').strip()
        if not isinstance(k,str) or k not in mapping or mapping[k].startswith('method.')!=(scope=='method'): fail(f'Row {i}: unsupported key for scope')
        if scope=='method' and not method: fail(f'Row {i}: method required')
        identity=(k,method.casefold() if scope=='method' else '')
        if identity in seen: fail(f'Row {i}: duplicate parameter')
        seen.add(identity)
        for field in ('unit','source','reference_year'):
            if not str(r.get(field) or '').strip(): fail(f'Row {i}: {field} required')
        try:
            v=r.get('value')
            def num(x):
                if isinstance(x,bool): raise ValueError()
                n=float(x)
                if not math.isfinite(n) or n<0: raise ValueError()
                return n
            if k in SERIES:
                if isinstance(v,str): v=json.loads(v) if v.strip().startswith('[') else v.split(',')
                if not isinstance(v,list) or not 1<=len(v)<=100: raise ValueError()
                v=[num(x) for x in v]
                if max(v)>1 or (k=='continuation' and any(b>a for a,b in zip(v,v[1:]))): raise ValueError()
            elif k=='national_mmr_by_year':
                if isinstance(v,str): v=json.loads(v) if v.strip().startswith('{') else dict(x.split(':') for x in v.split(','))
                if not isinstance(v,dict) or not v: raise ValueError()
                v={str(int(y)):num(x) for y,x in v.items()}
                if any(not 1900<=int(y)<=2200 for y in v): raise ValueError()
            else:
                v=num(v)
                if k in PROPORTIONS and v>1: raise ValueError()
                if k in {'units_per_year','duration_years'} and v<=0: raise ValueError()
                if k=='duration_years' and (not v.is_integer() or v>100): raise ValueError()
                if k=='median_age' and not 0<=v<=100: raise ValueError()
                if k=='stillbirth_rate_per_1000' and v>=1000: raise ValueError()
            r['value']=v
        except (ValueError,TypeError,OverflowError): fail(f'Row {i} ({k}): invalid numeric value or range')
    return data
