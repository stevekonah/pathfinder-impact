"""Read-only new analysis from archived country and method defaults."""
from contextlib import closing
from dataclasses import asdict
import math
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .security import require
from .context import archive_connection
from .cost_engine import archived_row
from .unified_engine import calculate, annual_calculate
from impact_v4.engine import Setup, MethodInput
router=APIRouter(prefix='/api/v5/quick-analysis')
auth=require('org_admin','mel_officer','approver')
CURVES={78:(121,5,271),79:(122,4,271),80:(123,3,271),81:(117,10,270),82:(118,5,270),83:(119,5,270),84:(120,3,270),98:(124,5,272)}
IDS=list(range(76,85))+list(range(86,101))
def catalog():
    with closing(archive_connection()) as db:
        countries=[]
        for row, in db.execute("select distinct row from cells join sheets on sheet_id=id where name='All Country Natl Data_1' and col=2 and row>4"):
            v=archived_row(db,'All Country Natl Data_1',row)
            if isinstance(v.get(2),(int,float)) and isinstance(v.get(1),str) and all(isinstance(v.get(k),(int,float)) for k in (83,84,252,254,267,268,270,271,272,273,274,277,279,281)):
                countries.append({'row':row,'name':v[1]})
        methods=[]
        for i in IDS:
            s=archived_row(db,'Single Country Set Up',i); methods.append({'id':i,'name':s.get(2) or s[3],'unit':'procedures / devices' if i<85 else 'cycles' if i in (90,96,97) else 'doses' if i in (93,94,95,100) else 'reported units'})
    return {'countries':sorted(countries,key=lambda x:x['name']),'methods':methods}
@router.get('/catalog')
def get_catalog(user=Depends(auth)): return catalog()
class Input(BaseModel):
    name:str=Field(min_length=1,max_length=160)
    country_row:int
    year:int=Field(ge=2020,le=2026)
    horizon:str
    quantities:dict[int,float]
    services:float=Field(ge=0,allow_inf_nan=False)
    pac_share:float=Field(ge=0,le=1,allow_inf_nan=False)
def build(p):
    if p.horizon not in ('annual','life') or not p.quantities or any(k not in IDS or not math.isfinite(v) or v<0 for k,v in p.quantities.items()): raise ValueError('Invalid method quantities or reporting purpose')
    with closing(archive_connection()) as db:
        v=archived_row(db,'All Country Natl Data_1',p.country_row); s=lambda r:archived_row(db,'Single Country Set Up',r)
        setup=Setup(comparison_pregnancy_rate=v[273],abortion_share=v[277],unsafe_abortion_share=v[279],unsafe_abortion_mmr_ratio=v[281],miscarriages_per_abortion=s(59)[4],miscarriages_per_late_pregnancy=s(58)[4],stillbirth_rate_per_1000=v[274],maternal_yll_per_death=v[254],maternal_yld_to_yll_ratio=v[252],pbi_deaths_per_birth=v[267],pbi_yll_per_death=s(72)[4]); methods=[]
        for i,n in p.quantities.items():
            a=s(i); kw=dict(method_name=a.get(2) or a[3],services={p.year:n},cyp_factor=a[7],effectiveness=a[4]);
            if i in (76,77): m=MethodInput(category='permanent',median_age=v[268],annual_survival=[1.]*math.ceil(50-v[268]),**kw)
            elif i in CURVES:
                r,d,age=CURVES[i]; c=s(r); m=MethodInput(category='lapm',median_age=v[age],duration_years=d,continuation=[1.]+[c[k] for k in range(4,4+d)],**kw)
            else: m=MethodInput(category='short_term',units_per_year=a[5],**kw)
            methods.append(asdict(m))
    return dict(project_name=p.name,country=v[1],start_year=p.year,end_year=p.year,setup=asdict(setup),methods=methods,fy26_source={'reference_country_row':p.country_row})
@router.post('')
def run(p:Input,user=Depends(auth)):
    try:
        if p.country_row not in {c['row'] for c in catalog()['countries']}: raise ValueError('Select a supported country')
        data=build(p); fn=annual_calculate if p.horizon=='annual' else calculate
        return {'analysis':p.model_dump(),**fn(data,p.year,p.services,p.pac_share)}
    except (ValueError,KeyError,TypeError,OverflowError) as e: raise HTTPException(422,str(e))

# Personal, organisation-isolated immutable research snapshots. Never publish to approved reports.
from .security import connect, now, audit
import json, secrets

def snapshot_table(c):
    c.execute('CREATE TABLE IF NOT EXISTS quick_snapshots (id TEXT PRIMARY KEY, org_id TEXT NOT NULL, user_id TEXT NOT NULL, created_at TEXT NOT NULL, payload TEXT NOT NULL)')

@router.post('/saved')
def save_analysis(p:Input,user=Depends(auth)):
    result=run(p,user)
    sid=secrets.token_hex(16)
    with closing(connect()) as c, c:
        snapshot_table(c)
        c.execute('INSERT INTO quick_snapshots VALUES (?,?,?,?,?)',(sid,user['org_id'],user['id'],now(),json.dumps(result,allow_nan=False)))
        audit(c,user,'create','quick_snapshot',sid,{'name':p.name})
    return {'id':sid,**result}

@router.get('/saved')
def saved_analyses(user=Depends(auth)):
    with closing(connect()) as c, c:
        snapshot_table(c)
        return [{'id':r['id'],'created_at':r['created_at'],'name':json.loads(r['payload'])['analysis']['name']} for r in c.execute('SELECT id,created_at,payload FROM quick_snapshots WHERE org_id=? AND user_id=? ORDER BY created_at DESC',(user['org_id'],user['id']))]

@router.get('/saved/{sid}')
def saved_analysis(sid:str,user=Depends(auth)):
    with closing(connect()) as c, c:
        snapshot_table(c)
        r=c.execute('SELECT payload FROM quick_snapshots WHERE id=? AND org_id=? AND user_id=?',(sid,user['org_id'],user['id'])).fetchone()
        if not r: raise HTTPException(404,'Saved analysis not found')
        return {'id':sid,**json.loads(r['payload'])}
