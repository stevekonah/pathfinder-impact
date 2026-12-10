"""Research market-share planning, MSI 6.2. Explicit denominator inputs."""
import math
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .quick_analysis import auth, catalog, build, Input
from .national_planning import Plan, plan
from .unified_engine import calculate
router=APIRouter(prefix='/api/v5/market-planning')
class MarketPlan(BaseModel):
    country_row:int
    baseline_year:int=Field(ge=2020,le=2029)
    target_year:int=Field(ge=2021,le=2030)
    market_type:str
    market_size:dict[int,float]
    increase_pp:float=Field(ge=0,le=100,allow_inf_nan=False)
    denominator_source:str=Field(min_length=1)
    population:dict[int,float]={}
    historical_services:dict[int,dict[int,float]]|None=None
    history_confirmed:bool=False
    method_mix:dict[int,float]={}
    baseline_services:float|None=Field(default=None,ge=0,allow_inf_nan=False)

def market_plan(p):
    if p.target_year<=p.baseline_year or p.market_type not in ('fp','sac','pac'): raise ValueError('Invalid market or years')
    if not p.denominator_source.strip(): raise ValueError('Denominator source required')
    if p.country_row not in {c['row'] for c in catalog()['countries']}: raise ValueError('Unsupported country')
    years=range(p.baseline_year,p.target_year+1)
    if any(not math.isfinite(p.market_size.get(y,0)) or p.market_size.get(y,0)<=0 for y in years): raise ValueError('Positive market denominator required every year')
    if p.market_type=='fp':
        if p.baseline_services is not None: raise ValueError('FP baseline must use historical services')
        q=Plan(country_row=p.country_row,baseline_year=p.baseline_year,target_year=p.target_year,population=p.population,historical_services=p.historical_services,history_confirmed=p.history_confirmed,method_mix=p.method_mix,goal='additional_users',increase=0)
        result=plan(q,market_sizes=p.market_size,market_increase=p.increase_pp)
        base=result['baseline_users']; rows=result['years']
    else:
        if p.baseline_services is None or p.historical_services is not None or p.method_mix: raise ValueError('Supply baseline SAC or PAC service count only; subtype allocation not supported')
        base=p.baseline_services; rows=[]
        payload=build(Input(name='Market plan',country_row=p.country_row,year=2026,horizon='life',quantities={95:0},services=0,pac_share=0))
        for y in list(years)[1:]:
            share=base/p.market_size[p.baseline_year]+p.increase_pp/100*(y-p.baseline_year)/(p.target_year-p.baseline_year)
            if share>1: raise ValueError('Target market share exceeds 100%')
            n=share*p.market_size[y]
            rows.append(dict(year=y,target_services=n,achieved_services=n,service_lifespan_impacts=calculate(payload,y,n,int(p.market_type=='pac'))['results']))
    baseline_share=base/p.market_size[p.baseline_year]
    if baseline_share+p.increase_pp/100>1+1e-9: raise ValueError('Target market share exceeds 100%')
    for r in rows:
        y=r['year']; r['market_size']=p.market_size[y]; r['target_share']=baseline_share+p.increase_pp/100*(y-p.baseline_year)/(p.target_year-p.baseline_year); r['achieved_share']=r.get('achieved_users',r.get('achieved_services'))/p.market_size[y]; r['share_residual']=r['achieved_share']-r['target_share']
    return dict(status='experimental_market_plan',market_type=p.market_type,baseline_share=baseline_share,denominator_source=p.denominator_source,years=rows,notes='FP denominator is eligible annual contraceptive users, SAC/PAC denominator is the applicable national abortion market estimate. Explicit user-supplied denominators; no automatic market projection or subtype allocation. Total lifespan impacts, not incremental national impacts. Estimates, not quotas.')
@router.post('')
def preview(p:MarketPlan,user=Depends(auth)):
    try: return market_plan(p)
    except (ValueError,KeyError,TypeError,IndexError,ZeroDivisionError,OverflowError) as e: raise HTTPException(422,str(e))
