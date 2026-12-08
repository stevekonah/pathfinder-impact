"""Stateless sensitivity analysis; no project persistence or cross-tenant reads."""
from dataclasses import replace
from impact_v4.engine import Setup, MethodInput, run_model
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from impact_v5.security import current_user
from typing import Any
import math
router=APIRouter(prefix='/api/v5')

def sensitivity(setup, methods, start, end, factors):
    if not 1 <= len(factors) <= 10 or any(not math.isfinite(f) or not 0 <= f <= 10 for f in factors):
        raise ValueError('Supply 1–10 service multipliers between 0 and 10')
    if len(methods)>50: raise ValueError('At most 50 methods')
    if any(m.duration_years is not None and not 1 <= m.duration_years <= 50 for m in methods): raise ValueError('Duration must be 1–50 years')
    def calculate(f):
        result=run_model(setup,[replace(m,services={y:n*f for y,n in m.services.items()}) for m in methods],start,end)
        return {h:{k:sum(row[k] for row in rows.values()) for k in sorted(set.intersection(*(set(row) for row in rows.values())))} for h,rows in [('annual',result['annual']),('lifetime',result['lifetime_by_provision_year'])]}
    baseline=calculate(1)
    cases=[]
    for f in factors:
        totals=calculate(f)
        cases.append({'service_multiplier':f,'totals':totals,'difference_from_baseline':{h:{k:v-baseline[h][k] for k,v in row.items()} for h,row in totals.items()}})
    return {'baseline':baseline,'cases':cases,'note':'Annual users are user-years, not unique people. Annual and lifetime horizons must not be added. Fixed assumptions; service volume sensitivity only.'}

class SensitivityRequest(BaseModel):
    setup:dict[str,Any]
    methods:list[dict[str,Any]]=Field(max_length=50)
    start_year:int
    end_year:int
    factors:list[float]=Field(min_length=1,max_length=10)

@router.post('/scenario-sensitivity')
def scenario_sensitivity(req:SensitivityRequest,authorization:str|None=Header(default=None)):
    current_user(authorization)
    try:
        return sensitivity(Setup(**req.setup),[MethodInput(**{**m,'services':{int(y):n for y,n in m.get('services',{}).items()}}) for m in req.methods],req.start_year,req.end_year,req.factors)
    except (ValueError,TypeError,KeyError,OverflowError) as exc: raise HTTPException(422,str(exc))
