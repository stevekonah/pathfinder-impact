"""Currency-separated financial reporting; exact annual impact coverage only."""
import math
from collections import defaultdict
from fastapi import APIRouter, Depends, Query, HTTPException
from .security import connect, current_user
from .scope import allowed
from .executive import executive
router=APIRouter(prefix='/api/v5',tags=['Financial intelligence'])
ROLES={'org_admin','platform_admin','finance_officer','executive_viewer','regional_admin','country_manager'}
@router.get('/executive-finance')
def finance(year:int=Query(ge=1900,le=2200),unit_id:str='',programme:str='',country:str='',user=Depends(current_user)):
    if user['role'] not in ROLES: raise HTTPException(403,'Financial access required.')
    base=executive(year=year,unit_id=unit_id,programme=programme,country=country,user=user)
    with connect() as c:
        ids=allowed(c,user); units={r['id']:dict(r) for r in c.execute('SELECT id,parent_id,name FROM org_units WHERE org_id=? AND active=1',(user['org_id'],)) if r['id'] in ids}
        if unit_id:
            ids={unit_id}
            while True:
                expanded=ids|{i for i,u in units.items() if u['parent_id'] in ids}
                if expanded==ids:break
                ids=expanded
        rows=[dict(r) for r in c.execute('SELECT unit_id,programme,currency,budget,actual,commitments FROM finance WHERE org_id=? AND year=?',(user['org_id'],year)) if r['unit_id'] in ids and (not programme or r['programme']==programme)]
    groups=defaultdict(list)
    for r in rows: groups[r['unit_id'],r['programme'],r['currency']].append(r)
    portfolio={(r['unit_id'],r['programme']):r for r in base['portfolio']}; out=[]; totals={}
    for (uid,p,cur),records in sorted(groups.items()):
        match=portfolio.get((uid,p))
        if country and not match:continue
        amounts={k:sum(r[k] for r in records) for k in ('budget','actual','commitments')}
        if not all(math.isfinite(v) and v>=0 for v in amounts.values()):raise HTTPException(409,'Invalid financial records.')
        b,a,m=(amounts[k] for k in ('budget','actual','commitments'))
        # Multiple currencies for one coverage cannot each claim the full impact denominator.
        unique=sum(1 for u,q,c in groups if (u,q)==(uid,p))==1
        row=dict(unit_id=uid,unit=units[uid]['name'],programme=p,currency=cur,**amounts,utilisation_pct=100*a/b if b else None,remaining=b-a,uncommitted=b-a-m,over_budget=a+m>b,record_count=len(records))
        for k in ('pregnancies_averted','cyp'):
            v=match.get(k) if match and unique else None
            row['cost_per_'+k]=a/v if v is not None and v>0 else None
        out.append(row)
        t=totals.setdefault(cur,dict(currency=cur,budget=0,actual=0,commitments=0))
        for k,v in amounts.items():t[k]+=v
    for t in totals.values():t['utilisation_pct']=100*t['actual']/t['budget'] if t['budget'] else None
    return dict(year=year,rows=out,currency_totals=list(totals.values()),note='Annual recorded amounts by currency; no FX conversion. Cost ratios require exact approved unit/programme coverage and a single currency. Unassigned finance excluded; parent and child financial records may overlap and require reconciliation.')
