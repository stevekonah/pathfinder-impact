"""Explicit combined-service sensitivity; never overwrites approved results."""
import json, math
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .security import require, connect
router=APIRouter(prefix='/api/v5/scientific-preview')

def combined_unsafe(fp_abortions, services, pac_share, unsafe_share):
    if not all(math.isfinite(x) for x in (fp_abortions,services,pac_share,unsafe_share)) or min(fp_abortions,services)<0 or not 0<=pac_share<=1 or not 0<=unsafe_share<=1:
        raise ValueError('Invalid service quantities or probabilities')
    sac=services*(1-pac_share)
    return {'fp_unsafe':fp_abortions*unsafe_share,'sac_unsafe':sac*unsafe_share,'total_unsafe':(fp_abortions+sac)*unsafe_share,'pac_services':services*pac_share,'sac_services':sac}

class Preview(BaseModel):
    project_id:str
    year:int=Field(ge=1900,le=2200)
    services:float=Field(ge=0,allow_inf_nan=False)
    pac_share:float=Field(ge=0,le=1,allow_inf_nan=False)

@router.post('')
def preview(data:Preview,user=Depends(require('org_admin','mel_officer','approver'))):
    with connect() as c:
        row=c.execute('select payload,results from v5_projects where id=? and org_id=?',(data.project_id,user['org_id'])).fetchone()
    if not row: raise HTTPException(404,'Scenario not found')
    p,r=map(json.loads,row); life=r.get('lifetime_by_provision_year',{}).get(str(data.year),{})
    try: out=combined_unsafe(life['abortions_averted'],data.services,data.pac_share,p['setup']['unsafe_abortion_share'])
    except (KeyError,TypeError,ValueError): raise HTTPException(422,'Missing or invalid saved assumptions or results')
    return {'results':out,'reference':{'unsafe_share':p['setup']['unsafe_abortion_share'],'source':'Saved scenario snapshot; MSI Single Country Set Up D57 allocation'},'status':'experimental_preview','notes':'No saved results changed. Mortality, DALYs and costs not recalculated.'}
