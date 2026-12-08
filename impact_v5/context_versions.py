"""Country-bound immutable contextual overrides for unified research previews."""
import json, secrets
from contextlib import closing
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from .security import connect, require, audit, now
from .context import countries
router=APIRouter(prefix='/api/v5/context-versions')
class Parameters(BaseModel):
    comparison_pregnancy_rate:float|None=Field(None,ge=0,le=1,allow_inf_nan=False)
    abortion_share:float|None=Field(None,ge=0,le=1,allow_inf_nan=False)
    unsafe_abortion_share:float|None=Field(None,ge=0,le=1,allow_inf_nan=False)
    stillbirth_rate_per_1000:float|None=Field(None,ge=0,lt=1000,allow_inf_nan=False)
    miscarriages_per_abortion:float|None=Field(None,ge=0,le=1,allow_inf_nan=False)
    miscarriages_per_late_pregnancy:float|None=Field(None,ge=0,le=1,allow_inf_nan=False)
    unsafe_abortion_mmr_ratio:float|None=Field(None,ge=0,allow_inf_nan=False)
    maternal_yll_per_death:float|None=Field(None,ge=0,allow_inf_nan=False)
    maternal_yld_to_yll_ratio:float|None=Field(None,ge=0,allow_inf_nan=False)
    pbi_deaths_per_birth:float|None=Field(None,ge=0,le=1,allow_inf_nan=False)
    pbi_yll_per_death:float|None=Field(None,ge=0,allow_inf_nan=False)
    mmr_2015:float|None=Field(None,gt=0,le=100000,allow_inf_nan=False)
    mmr_2020:float|None=Field(None,gt=0,le=100000,allow_inf_nan=False)
    abortion_ratio:float|None=Field(None,ge=0,allow_inf_nan=False)
    sac_fatality:float|None=Field(None,ge=0,le=100000,allow_inf_nan=False)
    sac_yll:float|None=Field(None,ge=0,allow_inf_nan=False)
    sac_yld_ratio:float|None=Field(None,ge=0,allow_inf_nan=False)
    model_config=ConfigDict(extra="forbid")
class Version(BaseModel):
    country_code:int
    name:str=Field(min_length=1,max_length=120)
    source:str=Field(min_length=1,max_length=500)
    reference_year:int=Field(ge=1900,le=2200)
    parameters:Parameters

def ensure(c):
    c.execute('CREATE TABLE IF NOT EXISTS context_versions(id TEXT PRIMARY KEY, org_id TEXT NOT NULL, country_code INTEGER NOT NULL, name TEXT NOT NULL, version INTEGER NOT NULL, source TEXT NOT NULL, reference_year INTEGER NOT NULL, parameters TEXT NOT NULL, created_at TEXT NOT NULL, created_by TEXT NOT NULL, UNIQUE(org_id,country_code,name,version))')
def unpack(r):
    d=dict(r); d['parameters']=json.loads(d['parameters']); return d
@router.post('')
def create(data:Version,user=Depends(require('org_admin'))):
    params=data.parameters.model_dump(exclude_none=True)
    if not params or not any(x['code']==data.country_code for x in countries()): raise HTTPException(422,'Valid country and at least one parameter required')
    with closing(connect()) as c,c:
        c.execute('BEGIN IMMEDIATE'); ensure(c)
        version=c.execute('SELECT COALESCE(MAX(version),0)+1 FROM context_versions WHERE org_id=? AND country_code=? AND name=?',(user['org_id'],data.country_code,data.name)).fetchone()[0]
        pid=secrets.token_hex(16)
        c.execute('INSERT INTO context_versions VALUES(?,?,?,?,?,?,?,?,?,?)',(pid,user['org_id'],data.country_code,data.name,version,data.source,data.reference_year,json.dumps(params),now(),user['id']))
        audit(c,user,'create','context_version',pid,{'version':version})
    return {'id':pid,'version':version}
@router.get('')
def listing(user=Depends(require('org_admin','mel_officer','approver'))):
    with closing(connect()) as c,c:
        ensure(c); return [unpack(r) for r in c.execute('SELECT * FROM context_versions WHERE org_id=? ORDER BY name,version DESC',(user['org_id'],))]
def resolve(pid,user,code):
    with closing(connect()) as c,c:
        ensure(c); r=c.execute('SELECT * FROM context_versions WHERE id=? AND org_id=? AND country_code=?',(pid,user['org_id'],code)).fetchone()
    if not r: raise HTTPException(404,'Context version not found for this country')
    return unpack(r)
