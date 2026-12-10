"""Read-only bridge from owned planning datasets to existing solvers."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from .quick_analysis import auth
from .planning_data import get, Dataset, validate
from .national_planning import Plan, plan
from .organisation_planning import OrganisationPlan, organisation_plan
from .market_planning import MarketPlan, market_plan
router=APIRouter(prefix='/api/v5/planning-workflow')
class Request(BaseModel):
    dataset_id:str
    baseline_year:int
    target_year:int
    perspective:str
    goal:str
    increase:float
    baseline_contribution_confirmed:bool=False
    baseline_services:float|None=None
    population_basis:str='all'

def solve(d,p):
    validate(d)
    if not 2020<=p.baseline_year<p.target_year<=2030: raise ValueError('Choose baseline and target years between 2020 and 2030')
    history={}
    for r in d.records:
        if r.year<=p.baseline_year:
            if r.provenance!='actual': raise ValueError('Historical baseline requires actual records')
            history.setdefault(r.year,{})[r.method_id]=r.quantity
    mix={y:d.method_mixes.get(y) for y in range(p.baseline_year+1,p.target_year+1)}
    first=next(iter(mix.values()))
    if p.goal not in ('sac','pac') and (not first or any(v!=first for v in mix.values())): raise ValueError('Supply the same method mix for every planning year; varying mixes are not yet supported')
    common=dict(country_row=d.country_row,baseline_year=p.baseline_year,target_year=p.target_year,population=d.population)
    if p.goal in ('fp','sac','pac'):
        if p.perspective!='organisation': raise ValueError('Market goals require organisation mode')
        return market_plan(MarketPlan(**common,market_type=p.goal,market_size=d.market_sizes,increase_pp=p.increase,denominator_source=d.assumption_source,historical_services=history if p.goal=='fp' else None,history_confirmed=d.history_confirmed,method_mix=first if p.goal=='fp' else {},baseline_services=p.baseline_services))
    common.update(historical_services=history,history_confirmed=d.history_confirmed,method_mix=first,goal=p.goal,increase=p.increase,population_basis=p.population_basis)
    if p.perspective=='organisation': return organisation_plan(OrganisationPlan(**common,client_profiles=d.client_profiles,baseline_contribution_confirmed=p.baseline_contribution_confirmed))
    if p.perspective=='country': return plan(Plan(**common))
    raise ValueError('Choose modelling perspective')
@router.post('')
def run(p:Request,user=Depends(auth)):
    d=get(p.dataset_id,user)
    try: return {'dataset_id':p.dataset_id,'request':p.model_dump(),**solve(Dataset(**d),p)}
    except (ValueError,KeyError,TypeError,IndexError,ZeroDivisionError,OverflowError) as e: raise HTTPException(422,str(e))
