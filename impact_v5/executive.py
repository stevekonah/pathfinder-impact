"""Read-only executive reporting over approved selections, never draft scenarios."""
import json, math
from fastapi import APIRouter, Depends, Query, HTTPException
from .security import connect, current_user
from .performance import ensure, METRICS
from .scope import SCOPED, ensure_reviews
router=APIRouter(prefix='/api/v5',tags=['Executive'])
KEYS=(*METRICS,'abortions_averted','unsafe_abortions_averted','child_deaths_averted')
def total(rows,key):
    vals=[r.get(key) for r in rows]
    return sum(vals) if vals and all(isinstance(v,(int,float)) and math.isfinite(v) for v in vals) else None
@router.get('/executive')
def executive(year:int=Query(ge=1900,le=2200),country:str='',programme:str='',user=Depends(current_user)):
    if user['role'] in SCOPED: raise HTTPException(403,'Use assigned-unit workspace.')
    org=user['org_id']
    with connect() as c:
        ensure(c); ensure_reviews(c)
        rows=[dict(r) for r in c.execute('SELECT s.unit_id,s.programme,p.country,p.name,p.results,p.payload FROM reporting_selection s JOIN v5_projects p ON p.id=s.scenario_id AND p.org_id=s.org_id JOIN org_units u ON u.id=s.unit_id AND u.org_id=s.org_id WHERE s.org_id=? AND s.year=? AND u.active=1',(org,year))]
        issues=dict(c.execute("SELECT COUNT(*) open,COALESCE(SUM(CASE WHEN severity='critical' THEN 1 ELSE 0 END),0) critical FROM issues WHERE org_id=? AND status NOT IN ('resolved','closed')",(org,)).fetchone())
        reviews={r['status']:r['n'] for r in c.execute('SELECT status,COUNT(*) n FROM scenario_reviews WHERE org_id=? GROUP BY status',(org,))}
        count=c.execute('SELECT COUNT(*) FROM v5_projects WHERE org_id=?',(org,)).fetchone()[0]
    options={'countries':sorted({r['country'] for r in rows if r['country']}),'programmes':sorted({r['programme'] for r in rows})}
    rows=[r for r in rows if (not country or r['country']==country) and (not programme or r['programme']==programme)]
    annual=[]; lifetime=[]; methods={}; portfolio=[]; method_complete=True
    for r in rows:
        result=json.loads(r['results']); a=result.get('annual',{}).get(str(year),{}).copy(); l=result.get('lifetime_by_provision_year',{}).get(str(year),{}).copy()
        # Engine initializes CYP to zero even without factors; do not present that as complete.
        inputs=json.loads(r['payload']).get('methods',[])
        if not inputs or any(m.get('cyp_factor') is None and float(m.get('services',{}).get(str(year),0) or 0)>0 for m in inputs):
            for k in ('cyp','incremental_cyp'): a.pop(k,None); l.pop(k,None)
        annual.append(a); lifetime.append(l)
        portfolio.append({k:r[k] for k in ('unit_id','programme','country','name')} | {'pregnancies_averted':a.get('pregnancies_averted'),'cyp':a.get('cyp')})
        if not result.get('methods'): method_complete=False
        for m in result.get('methods',[]):
            cohort=m.get('cohorts',{}).get(str(year))
            if cohort is None: method_complete=False; continue
            value=sum(v['pregnancies_averted'] for v in cohort) if isinstance(cohort,list) else cohort['pregnancies_averted']
            methods[m['method_name']]=methods.get(m['method_name'],0)+value
    return {'year':year,'options':options,'selected_count':len(rows),'annual':{k:total(annual,k) for k in KEYS},'lifetime':{k:total(lifetime,k) for k in KEYS},'method_contribution':sorted(methods.items(),key=lambda x:-x[1]) if method_complete else [],'portfolio':portfolio,'quality':{'organisation_wide':True,'saved_scenarios':count,'reviews':reviews,'issues':issues},'note':'Approved reporting selections only. Annual and provision-year lifetime estimates must not be added. Missing inputs remain unavailable; quality counts are organisation-wide, not filtered.'}
