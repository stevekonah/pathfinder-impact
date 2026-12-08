"""Read-only executive reporting over approved selections, never draft scenarios."""
import json, math
from fastapi import APIRouter, Depends, Query, HTTPException
from .security import connect, current_user
from .performance import ensure, METRICS
from .scope import SCOPED, ensure_reviews, allowed
router=APIRouter(prefix='/api/v5',tags=['Executive'])
KEYS=(*METRICS,'abortions_averted','unsafe_abortions_averted','child_deaths_averted')
def total(rows,key):
    vals=[r.get(key) for r in rows]
    return sum(vals) if vals and all(isinstance(v,(int,float)) and math.isfinite(v) for v in vals) else None
@router.get('/executive')
def executive(year:int=Query(ge=1900,le=2200),country:str='',programme:str='',unit_id:str='',user=Depends(current_user),scientific:bool=False,pac_share:float|None=Query(default=None,ge=0,le=1)):
    org=user['org_id']
    with connect() as c:
        ensure(c); ensure_reviews(c)
        ids=allowed(c,user)
        units={r['id']:dict(r) for r in c.execute('SELECT id,parent_id,name,unit_type FROM org_units WHERE org_id=? AND active=1 ORDER BY name,id',(org,)) if r['id'] in ids}
        for u in units.values():
            if u['parent_id'] not in units: u['parent_id']=None
        if unit_id and unit_id not in units: raise HTTPException(404,'Reporting unit not found.')
        def descendants(root):
            found={root}
            while True:
                expanded=found|{i for i,u in units.items() if u['parent_id'] in found}
                if expanded==found: return found
                found=expanded
        scope=descendants(unit_id) if unit_id else ids

        rows=[dict(r) for r in c.execute('SELECT s.scenario_id,s.unit_id,s.programme,p.country,p.name,p.results,p.payload FROM reporting_selection s JOIN v5_projects p ON p.id=s.scenario_id AND p.org_id=s.org_id JOIN org_units u ON u.id=s.unit_id AND u.org_id=s.org_id WHERE s.org_id=? AND s.year=? AND u.active=1',(org,year))]
        issues=dict(c.execute("SELECT COUNT(*) open,COALESCE(SUM(CASE WHEN severity='critical' THEN 1 ELSE 0 END),0) critical FROM issues WHERE org_id=? AND status NOT IN ('resolved','closed')",(org,)).fetchone())
        reviews={r['status']:r['n'] for r in c.execute('SELECT status,COUNT(*) n FROM scenario_reviews WHERE org_id=? GROUP BY status',(org,))}
        count=c.execute('SELECT COUNT(*) FROM v5_projects WHERE org_id=?',(org,)).fetchone()[0]
    rows=[r for r in rows if r['unit_id'] in scope]
    options={'countries':sorted({r['country'] for r in rows if r['country']}),'programmes':sorted({r['programme'] for r in rows})}
    rows=[r for r in rows if (not country or r['country']==country) and (not programme or r['programme']==programme)]
    breadcrumbs=[]; cursor=unit_id; seen=set()
    while cursor in units and cursor not in seen:
        seen.add(cursor); breadcrumbs.insert(0,units[cursor]); cursor=units[cursor]['parent_id']
    children=[u for u in units.values() if (u['parent_id']==unit_id if unit_id else u['parent_id'] not in units)]
    comparison=[]
    for child in children:
        subtree=descendants(child['id']); selected=[r for r in rows if r['unit_id'] in subtree]
        annual_rows=[json.loads(r['results']).get('annual',{}).get(str(year),{}) for r in selected]
        comparison.append({**child,'selected_count':len(selected),'active_units':len(subtree),'pregnancies_averted':total(annual_rows,'pregnancies_averted')})
    # Fail closed if historical selections violate the existing overlap invariant.
    selected_ids=[r['unit_id'] for r in rows]
    if len(set(selected_ids))!=len(selected_ids) or any((descendants(i)-{i}) & set(selected_ids) for i in selected_ids) or len({r['scenario_id'] for r in rows})!=len(rows):
        raise HTTPException(409,'Overlapping or duplicate reporting selections; resolve before aggregation.')
    if scientific:
        from .unified_engine import calculate
        from pathlib import Path
        if pac_share is None or not math.isfinite(pac_share):
            raise HTTPException(422,'Explicit PAC allocation required.')
        if org != 'fy26-uat' or year != 2026:
            raise HTTPException(422,'Scientific portfolio currently supports the private FY26 dataset only.')
        source=json.loads((Path(__file__).resolve().parents[1]/'private_seed/fy26_combined_services.json').read_text())
        computed=[]; unavailable=[]
        for r in rows:
            p=json.loads(r['payload']); item=source.get(str(p.get('fy26_source',{}).get('row')))
            if not item or item['project']!=p.get('project_name') or item['country']!=p.get('country'):
                unavailable.append(r['name']); continue
            try:
                result=calculate(p,year,item['services'],pac_share)['results']
                if not all(isinstance(v,(int,float)) and math.isfinite(v) for v in result.values()): raise ValueError('Nonfinite result')
            except (ValueError,KeyError,TypeError):
                unavailable.append(r['name']); continue
            computed.append({'name':r['name'],'country':r['country'],'programme':r['programme'],'services':item['services'],'results':result})
        keys=('cyp','pregnancies_averted','births_averted','abortions_averted','unsafe_abortions_averted','maternal_deaths_averted','child_deaths_averted','maternal_dalys_averted','child_dalys_averted','total_dalys_averted','healthcare_costs_saved')
        return {'year':year,'selected_count':len(rows),'computed_count':len(computed),'unavailable':unavailable,'pac_share':pac_share,'totals':{k:total([r['results'] for r in computed],k) if not unavailable else None for k in keys},'projects':computed,'note':'Provisional service-lifespan estimates on approved selection inputs; not approved outputs. PAC share is a modelling assumption; costs in 2022 GBP. Legacy annual reporting unchanged.'}
    annual=[]; lifetime=[]; methods={}; portfolio=[]; method_complete=True
    for r in rows:
        result=json.loads(r['results']); a=result.get('annual',{}).get(str(year),{}).copy(); l=result.get('lifetime_by_provision_year',{}).get(str(year),{}).copy()
        # Engine initializes CYP to zero even without factors; do not present that as complete.
        inputs=json.loads(r['payload']).get('methods',[])
        if not inputs or any(m.get('cyp_factor') is None and float(m.get('services',{}).get(str(year),0) or 0)>0 for m in inputs):
            for k in ('cyp','incremental_cyp'): a.pop(k,None); l.pop(k,None)
        annual.append(a); lifetime.append(l)
        portfolio.append({k:r[k] for k in ('unit_id','programme','country','name')} | {'pregnancies_averted':a.get('pregnancies_averted'),'cyp':a.get('cyp'),'maternal_deaths_averted':a.get('maternal_deaths_averted'),'total_dalys_averted':a.get('total_dalys_averted')})
        if not result.get('methods'): method_complete=False
        for m in result.get('methods',[]):
            cohort=m.get('cohorts',{}).get(str(year))
            if cohort is None: method_complete=False; continue
            value=sum(v['pregnancies_averted'] for v in cohort) if isinstance(cohort,list) else cohort['pregnancies_averted']
            methods[m['method_name']]=methods.get(m['method_name'],0)+value
    return {'year':year,'hierarchy':{'unit_id':unit_id,'breadcrumbs':breadcrumbs,'children':comparison,'active_units':len(scope),'direct_reporting':unit_id in selected_ids if unit_id else False},'options':options,'selected_count':len(rows),'annual':{k:total(annual,k) for k in KEYS},'lifetime':{k:total(lifetime,k) for k in KEYS},'method_contribution':sorted(methods.items(),key=lambda x:-x[1]) if method_complete else [],'portfolio':portfolio,'quality':None if user['role'] in SCOPED else {'organisation_wide':True,'saved_scenarios':count,'reviews':reviews,'issues':issues},'note':'Approved reporting selections only. Annual and provision-year lifetime estimates must not be added. Missing inputs remain unavailable; quality counts are organisation-wide, not filtered.'}
