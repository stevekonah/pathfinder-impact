"""RC2 research planner: MSI sections 5.1, 6.4 and 6.6. No database writes."""
import math
from functools import lru_cache
from contextlib import closing
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .quick_analysis import Input, build, catalog, auth
from .context import archive_connection
from .cost_engine import archived_row
from .survival_preview import reconstruct
from .unified_engine import calculate
from impact_v4.engine import lapm_cohort_users, short_term_users
router=APIRouter(prefix='/api/v5/national-planning')
class Plan(BaseModel):
    country_row:int
    baseline_year:int=Field(ge=2020,le=2029)
    target_year:int=Field(ge=2021,le=2030)
    population:dict[int,float]
    population_basis:str='all'
    baseline_cpr:dict[int,float]|None=None
    historical_services:dict[int,dict[int,float]]|None=None
    history_confirmed:bool=False
    method_mix:dict[int,float]
    goal:str
    increase:float=Field(ge=0,allow_inf_nan=False)

def plan(p, organisation=False, market_sizes=None, market_increase=0):
    if organisation and p.baseline_cpr is not None: raise ValueError("Organisation baseline requires programme service history")
    if p.target_year<=p.baseline_year or p.population_basis not in ('all','in_union') or p.goal not in ('cpr','additional_users'): raise ValueError('Invalid years, population basis or goal')
    if (p.baseline_cpr is None)==(p.historical_services is None): raise ValueError('Choose exactly one baseline source')
    if p.historical_services is not None and not p.history_confirmed: raise ValueError('Confirm historical coverage before planning')
    years=range(p.baseline_year,p.target_year+1)
    if any(not math.isfinite(p.population.get(y,0)) or p.population.get(y,0)<=0 for y in years): raise ValueError('Positive population required for every year')
    def valid(d):
        if any(not math.isfinite(v) or v<0 for v in d.values()): raise ValueError('Invalid negative or nonfinite input')
    valid(p.method_mix)
    if not math.isclose(sum(p.method_mix.values()),1,abs_tol=1e-9): raise ValueError('Client method mix must sum to 1')
    ids=set(p.method_mix)|set(p.baseline_cpr or {})|{i for d in (p.historical_services or {}).values() for i in d}
    if 100 in ids: raise ValueError('Emergency contraception is not an ongoing CPR method in this planner')
    if p.country_row not in {c['row'] for c in catalog()['countries']}: raise ValueError('Unsupported country')
    payload=build(Input(name='National plan',country_row=p.country_row,year=2026,horizon='life',quantities={i:0 for i in sorted(ids)},services=0,pac_share=0))
    methods=dict(zip(sorted(ids),payload['methods']))
    with closing(archive_connection()) as db: code=archived_row(db,'All Country Natl Data_1',p.country_row)[2]
    @lru_cache(None)
    def curve(i,y):
        m=methods[i]; w=m['wastage_rate']
        if m['category']=='permanent': return [r['users'] for r in reconstruct(code,y,1-w)['rows']]
        if m['category']=='lapm': return lapm_cohort_users(1,w,m['continuation'],m['duration_years'])
        return [short_term_users(1,w,m['units_per_year'])]
    history={}
    if p.baseline_cpr is not None:
        valid(p.baseline_cpr)
        if sum(p.baseline_cpr.values())>1: raise ValueError('Baseline CPR exceeds 100%')
        for i,r in p.baseline_cpr.items():
            if not r: continue
            d=len(curve(i,p.baseline_year)); ys=list(range(p.baseline_year-d+1,p.baseline_year+1)); denom=sum((j+1)*curve(i,y)[p.baseline_year-y] for j,y in enumerate(ys))
            if denom<=0: raise ValueError('No baseline conversion')
            for j,y in enumerate(ys): history.setdefault(y,{})[i]=(j+1)*r*p.population[p.baseline_year]/denom
    else:
        for y,d in p.historical_services.items():
            if not 1982<=y<=p.baseline_year: raise ValueError('Historical year outside range')
            valid(d); history[y]=dict(d)
    def users(y):
        return sum(n*curve(i,s)[y-s] for s,d in history.items() if s<=y for i,n in d.items() if n and y-s<len(curve(i,s)))
    base=users(p.baseline_year); rate=base/p.population[p.baseline_year]
    if rate>1+1e-9: raise ValueError('Baseline users exceed population')
    rows=[]
    national_history={y:dict(d) for y,d in history.items()}
    previous=base
    def counted(y):
        return sum(n*curve(i,s)[y-s] for s,d in national_history.items() if s<=y for i,n in d.items() if n and y-s<len(curve(i,s)))
    for y in range(p.baseline_year+1,p.target_year+1):
        fraction=(y-p.baseline_year)/(p.target_year-p.baseline_year)
        target=(rate+p.increase/100*fraction)*p.population[y] if p.goal=='cpr' else base+p.increase*fraction
        if market_sizes is not None:
            share=base/market_sizes[p.baseline_year]+market_increase/100*fraction
            if share>1 or market_sizes[y]>p.population[y] or market_sizes[p.baseline_year]>p.population[p.baseline_year]: raise ValueError('Invalid FP market size or target share')
            target=share*market_sizes[y]
        if target>p.population[y]+1e-8: raise ValueError('Target exceeds population')
        continuing=users(y); gap=max(0,target-continuing)
        if organisation:
            profile=p.client_profiles.get(y)
            if profile is None: raise ValueError('Client profile required for every planning year')
            a,c,b=profile.adopters,profile.continuers,profile.provider_changers
            if not math.isclose(a+c+b,1,abs_tol=1e-9): raise ValueError('Client profile must sum to 1')
            eligible=counted(y)
            maintenance=max(0,previous-eligible)
            growth=max(0,target-max(previous,eligible))
            if (growth>0 and a==0) or (maintenance+growth>0 and a+c==0): raise ValueError('Goal infeasible under client profile')
            gap=max(growth/a if a else 0,(maintenance+growth)/(a+c) if a+c else 0)
            # Apply the forward allocation rule, including excess adopters.
            maintain=min(maintenance,gap*(a+c))
            increase=max(0,gap*a-max(0,maintenance-gap*c))
            counted_new=maintain+increase
        # Mix is interpreted as new annual user equivalents, not commodity shares.
        quantities={i:gap*f/curve(i,y)[0] for i,f in p.method_mix.items() if f>0}
        history[y]=quantities; achieved=users(y)
        if achieved>p.population[y]+1e-8: raise ValueError('Continuing users exceed population')
        if organisation:
            national_history[y]={i:n*counted_new/gap if gap else 0 for i,n in quantities.items()}
            contribution=counted(y)
            previous=contribution
            if contribution>p.population[y]+1e-8: raise ValueError('Contribution exceeds population')
        for i,m in methods.items(): m['services']={y:quantities.get(i,0)}
        impact=calculate(payload,y,0,0)['results']
        rows.append(dict(year=y,target_users=target,continuing_users=continuing,achieved_users=achieved,achieved_cpr=achieved/p.population[y],residual=achieved-target,services=quantities,service_lifespan_impacts=impact))
        if organisation:
            rows[-1].update(target_contribution_users=target,continuing_contribution_users=eligible,maintenance_gap=maintenance,growth_gap=growth,new_user_equivalents=gap,maintained_users=maintain,increasing_users=increase,contribution_users=contribution,contribution_cpr=contribution/p.population[y],additional_national_users=contribution-base,contribution_residual=contribution-target,programme_users=achieved)
            rows[-1].pop('residual'); rows[-1].pop('achieved_cpr'); rows[-1].pop('target_users')
    return dict(status='experimental_organisation_plan' if organisation else 'experimental_national_plan' ,baseline_users=base,baseline_cpr=rate,baseline_source='reconstructed' if p.baseline_cpr is not None else 'user_confirmed_history',population_basis=p.population_basis,history={y:d for y,d in history.items() if y<=p.baseline_year},years=rows,notes='Fractional planning quantities; mix interpreted as annual user equivalents pending MSI client-mix reconciliation. Impacts are provision-cohort lifespan estimates, not national incremental impacts. No approved records changed.')
@router.post('')
def preview(p:Plan,user=Depends(auth)):
    try: return plan(p)
    except (ValueError,KeyError,TypeError,IndexError,ZeroDivisionError,OverflowError) as e: raise HTTPException(422,str(e))
