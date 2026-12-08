"""Experimental MMR projection and outcome risk; no writes to approved scenarios."""
import math,json
from contextlib import closing
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from .security import require,connect
from .context import archive_connection
router=APIRouter(prefix='/api/v5/mortality-preview')

def project_mmr(m15,m20,end=2055):
    if not all(math.isfinite(x) and x>0 for x in (m15,m20)) or not 2020<=end<=2055: raise ValueError('Invalid MMR inputs or horizon')
    decline=min(20,max(0,(m15-m20)/5)); out={2020:m20}
    for y in range(2021,end+1):
        prev=out[y-1]; out[y]=prev-decline if prev-decline>0 else prev
    return out

def risk(mmr, abortion_ratio, abortion_share, unsafe_share, unsafe_ratio, stillbirth, ma, mb):
    """Outcome accounting derived from sections 3.3.2–4; workbook parity pending."""
    if not all(math.isfinite(x) and x>=0 for x in (mmr,abortion_ratio,abortion_share,unsafe_share,unsafe_ratio,stillbirth,ma,mb)) or max(abortion_share,unsafe_share)>1 or stillbirth>=1000: raise ValueError('Invalid outcome assumptions')
    a=abortion_ratio/100; s=stillbirth/(1000-stillbirth); p=mmr/100000; safe=2/100000; unsafe=p*unsafe_ratio
    live=p-a*((1-unsafe_share)*safe+unsafe_share*unsafe)-p*(a*ma+mb*(1+s)+s)
    b=(1-abortion_share*(1+ma))/((1+s)*(1+mb))
    if live<0 or not 0<=b<=1: raise ValueError('Inconsistent pregnancy outcome risks')
    return b*live+abortion_share*((1-unsafe_share)*safe+unsafe_share*unsafe)+p*(abortion_share*ma+b*(s+mb*(1+s)))

class Request(BaseModel):
    project_id:str
    year:int=Field(ge=2020,le=2055)

@router.post('')
def preview(data:Request,user=Depends(require('org_admin','mel_officer','approver'))):
    with connect() as c:
        row=c.execute('select payload,results from v5_projects where id=? and org_id=?',(data.project_id,user['org_id'])).fetchone()
    if not row: raise HTTPException(404,'Scenario not found')
    try:
        p,r=map(json.loads,row); ref=p['fy26_source']['reference_country_row']; setup=p['setup']
        with closing(archive_connection()) as c:
            vals={k:json.loads(v) for k,v in c.execute("select col,value from cells join sheets on sheet_id=id where name='All Country Natl Data_1' and row=?",(ref,))}
        trend=project_mmr(vals[83],vals[84]); risks={y:risk(m,vals[259],setup['abortion_share'],setup['unsafe_abortion_share'],setup['unsafe_abortion_mmr_ratio'],setup['stillbirth_rate_per_1000'],setup['miscarriages_per_abortion'],setup['miscarriages_per_late_pregnancy']) for y,m in trend.items()}
        by_year={}
        for method in r['methods']:
            cohort=method['cohorts'][str(data.year)]
            for v in cohort if isinstance(cohort,list) else [dict(year=data.year,pregnancies_averted=cohort['pregnancies_averted'])]:
                y=v['year']; by_year[y]=by_year.get(y,0)+v['pregnancies_averted']
        rows=[dict(year=y,mmr=trend[y],pregnancies_averted=n,maternal_deaths_averted=n*risks[y]) for y,n in sorted(by_year.items()) if n!=0]
        return {'status':'experimental_preview','rows':rows,'fp_maternal_deaths_averted':sum(x['maternal_deaths_averted'] for x in rows),'source':f'All Country Natl Data_1 row {ref}, columns 83,84,259; saved scenario assumptions','notes':'FP only; uses saved pregnancy cohorts. No PAC/SAC mortality or workbook formula parity. No saved results changed.'}
    except (KeyError,TypeError,ValueError) as e: raise HTTPException(422,'Missing or inconsistent reference inputs: '+str(e))
