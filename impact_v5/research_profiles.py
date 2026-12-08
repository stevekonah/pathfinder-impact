"""Immutable organisation-specific research parameter versions; preview use only."""
import json,secrets
from contextlib import closing
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from .security import connect,require,now,audit
router=APIRouter(prefix='/api/v5/research-profiles')
class Profile(BaseModel):
    name:str=Field(min_length=1,max_length=120)
    source:str=Field(min_length=1,max_length=500)
    unsafe_share:float=Field(ge=0,le=1,allow_inf_nan=False)
    fatality:float=Field(ge=0,le=100000,allow_inf_nan=False)
    yll:float=Field(ge=0,allow_inf_nan=False)
    yld_ratio:float=Field(ge=0,allow_inf_nan=False)
def ensure(c):
    c.execute('CREATE TABLE IF NOT EXISTS research_profiles(id TEXT PRIMARY KEY,org_id TEXT NOT NULL,name TEXT NOT NULL,version INTEGER NOT NULL,source TEXT NOT NULL,parameters TEXT NOT NULL,created_at TEXT NOT NULL,created_by TEXT NOT NULL,UNIQUE(org_id,name,version))')
@router.post('')
def create(data:Profile,user=Depends(require('org_admin'))):
    with closing(connect()) as c, c:
        c.execute('BEGIN IMMEDIATE'); ensure(c)
        version=c.execute('SELECT COALESCE(MAX(version),0)+1 FROM research_profiles WHERE org_id=? AND name=?',(user['org_id'],data.name)).fetchone()[0]
        pid=secrets.token_hex(16)
        c.execute('INSERT INTO research_profiles VALUES(?,?,?,?,?,?,?,?)',(pid,user['org_id'],data.name,version,data.source,json.dumps(data.model_dump()),now(),user['id']))
        audit(c,user,'create','research_profile',pid,{'version':version})
    return {'id':pid,'version':version,'status':'experimental'}
@router.get('')
def list_profiles(user=Depends(require('org_admin','mel_officer','approver'))):
    with closing(connect()) as c, c:
        ensure(c); return [dict(r) for r in c.execute('SELECT id,name,version,source,parameters,created_at FROM research_profiles WHERE org_id=? ORDER BY name,version DESC',(user['org_id'],))]
