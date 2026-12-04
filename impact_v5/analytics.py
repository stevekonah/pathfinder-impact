"""Tenant-scoped comparative analytics; annual estimates only."""
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from .security import connect, current_user
from .performance import ensure, METRICS
router=APIRouter(prefix='/api/v5',tags=['Analytics'])
class Comparison(BaseModel):
    scenario_ids:list[str]=Field(min_length=2,max_length=10)
    year:int=Field(ge=1900,le=2200)

@router.post('/comparison')
def compare(data:Comparison,user=Depends(current_user)):
    if len(set(data.scenario_ids))!=len(data.scenario_ids): raise HTTPException(422,'Choose distinct scenarios.')
    rows=[]
    with connect() as c:
        for sid in data.scenario_ids:
            r=c.execute('SELECT id,name,country,results FROM v5_projects WHERE org_id=? AND id=?',(user['org_id'],sid)).fetchone()
            if not r: raise HTTPException(404,'Scenario not found.')
            a=json.loads(r['results']).get('annual',{}).get(str(data.year),{})
            rows.append(dict(id=r['id'],name=r['name'],country=r['country'],available=bool(a),metrics={k:a.get(k) for k in METRICS}))
    return dict(year=data.year,scenarios=rows,note='Alternatives are compared, never summed.')

@router.get('/trends')
def trends(start:int=Query(ge=1900,le=2200),end:int=Query(ge=1900,le=2200),user=Depends(current_user)):
    if end<start or end-start>30: raise HTTPException(422,'Choose an ordered range of at most 31 years.')
    with connect() as c:
        ensure(c)
        rows=c.execute('SELECT s.year,s.unit_id,p.results FROM reporting_selection s JOIN v5_projects p ON p.id=s.scenario_id AND p.org_id=s.org_id WHERE s.org_id=? AND s.year BETWEEN ? AND ?',(user['org_id'],start,end)).fetchall()
    out=[]; previous=None
    for y in range(start,end+1):
        selected=[r for r in rows if r['year']==y]; values=[json.loads(r['results']).get('annual',{}).get(str(y),{}) for r in selected]
        totals={k:sum(a[k] for a in values) if values and all(a.get(k) is not None for a in values) else None for k in METRICS}
        units={r['unit_id'] for r in selected}; comparable=bool(previous and units and units==previous[0]); change={k:(100*(v-previous[1][k])/previous[1][k] if comparable and v is not None and previous[1][k] not in (None,0) else None) for k,v in totals.items()}
        out.append(dict(year=y,reporting_units=len(units),totals=totals,change_pct=change,same_reporting_units=comparable)); previous=(units,totals)
    return dict(years=out,note='Approved annual results only. Changes require matching reporting units; assumptions may still differ.')
