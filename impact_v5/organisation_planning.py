"""Research-only organisation goal planner; MSI sections 4.3 and 6.3/6.5."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .national_planning import Plan, plan
from .quick_analysis import auth
router=APIRouter(prefix='/api/v5/organisation-planning')
class Profile(BaseModel):
    adopters:float=Field(ge=0,le=1,allow_inf_nan=False)
    continuers:float=Field(ge=0,le=1,allow_inf_nan=False)
    provider_changers:float=Field(ge=0,le=1,allow_inf_nan=False)
class OrganisationPlan(Plan):
    client_profiles:dict[int,Profile]
    baseline_contribution_confirmed:bool=False

def organisation_plan(p):
    if not p.baseline_contribution_confirmed: raise ValueError('Confirm baseline programme users represent baseline contribution')
    r=plan(p,organisation=True)
    r['notes']+=' Organisation contribution assumes other providers maintain baseline contributions; baseline programme users assumed eligible. Overshoot is possible under fixed client profile. Total service impacts are not incremental national impacts.'
    return r
@router.post('')
def preview(p:OrganisationPlan,user=Depends(auth)):
    try: return organisation_plan(p)
    except (ValueError,KeyError,TypeError,IndexError,ZeroDivisionError,OverflowError) as e: raise HTTPException(422,str(e))
