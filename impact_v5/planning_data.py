"""Versioned personal planning inputs, separate from approved service records."""
import csv, io, json, math, secrets
from contextlib import closing
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .quick_analysis import auth, catalog
from .security import connect, now, audit
router=APIRouter(prefix='/api/v5/planning-data')
class Record(BaseModel):
    year:int=Field(ge=1982,le=2030)
    method_id:int
    quantity:float=Field(ge=0,allow_inf_nan=False)
    provenance:str
    source:str=Field(min_length=1,max_length=500)
class Dataset(BaseModel):
    name:str=Field(min_length=1,max_length=160)
    country_row:int
    records:list[Record]=Field(max_length=2000)
    population:dict[int,float]={}
    method_mixes:dict[int,dict[int,float]]={}
    client_profiles:dict[int,dict[str,float]]={}
    market_sizes:dict[int,float]={}
    assumption_source:str=''
    history_confirmed:bool=False

def validate(p):
    cat=catalog(); ids={m['id'] for m in cat['methods']}
    if p.country_row not in {c['row'] for c in cat['countries']}: raise ValueError('Unsupported country')
    seen=set()
    for r in p.records:
        k=(r.year,r.method_id)
        if k in seen or r.method_id not in ids or r.provenance not in ('actual','reconstructed','projected') or not r.source.strip(): raise ValueError('Duplicate or invalid service record')
        seen.add(k)
    for d in (p.population,p.market_sizes):
        if any(not 1982<=y<=2030 or not math.isfinite(v) or v<=0 for y,v in d.items()): raise ValueError('Invalid denominator')
    for profiles,allowed in ((p.method_mixes,ids-{100}),(p.client_profiles,{'adopters','continuers','provider_changers'})):
        for y,d in profiles.items():
            if not 1982<=y<=2030 or not set(d)<=allowed or any(not math.isfinite(v) or v<0 for v in d.values()) or not math.isclose(sum(d.values()),1,abs_tol=1e-9): raise ValueError('Invalid annual distribution')
            if profiles is p.client_profiles and set(d)!=allowed: raise ValueError('Incomplete client profile')
    if (p.population or p.market_sizes or p.method_mixes or p.client_profiles) and not p.assumption_source.strip(): raise ValueError('Assumption source required')
    if p.history_confirmed and (not p.records or any(r.provenance!='actual' for r in p.records)): raise ValueError('Only actual records can be certified historical')
    return p

def parse_csv(text):
    reader=csv.DictReader(io.StringIO(text)); expected=['year','method_id','quantity','provenance','source']
    if reader.fieldnames!=expected: raise ValueError('Expected CSV columns: '+','.join(expected))
    rows=[]
    for row in reader:
        if None in row or any(v is None or not v.strip() for v in row.values()): raise ValueError('Blank or malformed row; use explicit zero')
        rows.append(Record(**row))
        if len(rows)>2000: raise ValueError('Too many rows')
    return rows
class Import(BaseModel):
    country_row:int
    csv_text:str=Field(max_length=500000)
@router.post('/preview-csv')
def preview(p:Import,user=Depends(auth)):
    try: return validate(Dataset(name='Import preview',country_row=p.country_row,records=parse_csv(p.csv_text))).model_dump()
    except ValueError as e: raise HTTPException(422,str(e))
def table(c):
    c.execute('CREATE TABLE IF NOT EXISTS planning_datasets (id TEXT PRIMARY KEY, org_id TEXT NOT NULL, user_id TEXT NOT NULL, created_at TEXT NOT NULL, payload TEXT NOT NULL)')
@router.post('')
def save(p:Dataset,user=Depends(auth)):
    try: validate(p)
    except ValueError as e: raise HTTPException(422,str(e))
    sid=secrets.token_hex(16)
    with closing(connect()) as c,c:
        table(c); c.execute('INSERT INTO planning_datasets VALUES (?,?,?,?,?)',(sid,user['org_id'],user['id'],now(),p.model_dump_json())); audit(c,user,'create','planning_dataset',sid,{'name':p.name})
    return {'id':sid,**p.model_dump()}
@router.get('')
def listing(user=Depends(auth)):
    with closing(connect()) as c,c:
        table(c); return [{'id':r['id'],'name':json.loads(r['payload'])['name'],'created_at':r['created_at']} for r in c.execute('SELECT * FROM planning_datasets WHERE org_id=? AND user_id=? ORDER BY created_at DESC',(user['org_id'],user['id']))]
@router.get('/{sid}')
def get(sid:str,user=Depends(auth)):
    with closing(connect()) as c,c:
        table(c); r=c.execute('SELECT payload FROM planning_datasets WHERE id=? AND org_id=? AND user_id=?',(sid,user['org_id'],user['id'])).fetchone()
        if not r: raise HTTPException(404,'Dataset not found')
        return {'id':sid,**json.loads(r['payload'])}
