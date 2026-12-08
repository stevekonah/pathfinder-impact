"""MSI archive-based direct healthcare cost reconstruction (research only)."""
import json, math
from contextlib import closing
from fastapi import APIRouter, Depends, HTTPException
from .context import archive_connection
from .security import require, connect
from .scientific_preview import Preview, combined_unsafe
from impact_v4.engine import Setup, birth_coefficient
router=APIRouter(prefix='/api/v5/cost-preview')

def archived_row(db,sheet,row):
    return {c:json.loads(v) for c,v in db.execute('select col,value from cells join sheets on sheet_id=id where name=? and row=?',(sheet,row))}

def estimate(code, pregnancies, births, fp_unsafe, sac_unsafe, stillbirth_rate=0):
    if not all(math.isfinite(x) and x>=0 for x in (pregnancies,births,fp_unsafe,sac_unsafe)) or births>pregnancies or fp_unsafe>pregnancies: raise ValueError('Invalid impact quantities')
    if not 0<=stillbirth_rate<1000: raise ValueError("Invalid stillbirth rate")
    all_births=births/(1-stillbirth_rate/1000)
    with closing(archive_connection()) as db:
        matches=db.execute("select row from cells join sheets on sheet_id=id where name='All Country Natl Data_2' and col=2 and cast(value as real)=? and row>4",(code,)).fetchall()
        if len(matches)!=1: raise ValueError('Cost reference not unique')
        row=matches[0][0]; v=archived_row(db,'All Country Natl Data_2',row); labels=archived_row(db,'All Country Natl Data_2',3)
        defaults={r:archived_row(db,'Single Country Set Up',r)[4] for r in (55,159,162,164,165)}
    fx=(1+defaults[164])*defaults[165]; components=[]
    for col in range(3,27):
        unit=v[col+24]; incidence=defaults[55] if col==19 else v[col]
        if not math.isfinite(unit) or unit<0 or not 0<=incidence<=1: raise ValueError('Invalid cost reference')
        basis=fp_unsafe if col==19 else pregnancies if col in (3,4,5,6,7,21) else births if col>=23 else all_births
        components.append(dict(service=labels[col],incidence=incidence,unit_cost_usd=unit,eligible_outcomes=basis,cost_gbp=basis*incidence*unit*fx,source_columns=[col,col+24]))
    fp=sum(x['cost_gbp'] for x in components); sac=sac_unsafe*defaults[55]*v[43]*fx
    return dict(fp_cost_gbp=fp,sac_cost_gbp=sac,healthcare_costs_saved=fp+sac,components=components,reference=dict(sheet='All Country Natl Data_2',row=row,defaults=defaults),currency='GBP',price_year=2022,notes='Full care assumption; reconstructed from archive, not Excel formula parity. Newborn costs use live births; workbook cached totals require further reconciliation.')

def scenario_inputs(project_id,user):
    with closing(connect()) as c:
        row=c.execute('select payload,results from v5_projects where id=? and org_id=?',(project_id,user['org_id'])).fetchone()
    if not row: raise HTTPException(404,'Scenario not found')
    return tuple(map(json.loads,row))

def country_code(p):
    with closing(archive_connection()) as db:
        return int(archived_row(db,'All Country Natl Data_1',p['fy26_source']['reference_country_row'])[2])

@router.post('')
def preview(data:Preview,user=Depends(require('org_admin','mel_officer','approver'))):
    p,r=scenario_inputs(data.project_id,user)
    try:
        life=r['lifetime_by_provision_year'][str(data.year)]; a=combined_unsafe(life['abortions_averted'],data.services,data.pac_share,p['setup']['unsafe_abortion_share'])
        return estimate(country_code(p),life['pregnancies_averted'],life['births_averted'],a['fp_unsafe'],a['sac_unsafe'],p['setup']['stillbirth_rate_per_1000'])
    except (KeyError,TypeError,ValueError) as e: raise HTTPException(422,str(e))
