"""Approved, scoped geographic reporting; coordinates are explicitly registered, never inferred."""
import csv, io
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from .security import connect, current_user, audit
from .executive import executive
from .scope import allowed
from .integrations import ensure as ensure_legacy
router=APIRouter(prefix='/api/v5')
class Location(BaseModel):
    latitude:float=Field(ge=-90,le=90,allow_inf_nan=False)
    longitude:float=Field(ge=-180,le=180,allow_inf_nan=False)
    source:str=Field(min_length=3,max_length=300)

def ensure(c):
    ensure_legacy(c)
    c.execute('CREATE TABLE IF NOT EXISTS geo_locations(org_id TEXT NOT NULL,unit_id TEXT NOT NULL,latitude REAL NOT NULL,longitude REAL NOT NULL,source TEXT NOT NULL,PRIMARY KEY(org_id,unit_id))')

@router.put('/spatial-portfolio/locations/{unit_id}')
def register(unit_id:str,data:Location,user=Depends(current_user)):
    if user['role']!='org_admin': raise HTTPException(403,'Administrator required')
    with connect() as c:
        ensure(c)
        if unit_id not in allowed(c,user): raise HTTPException(404,'Unit not found')
        c.execute('INSERT OR REPLACE INTO unit_locations VALUES(?,?,?,?)',(user['org_id'],unit_id,data.latitude,data.longitude))
        audit(c,user,'update','spatial_location',unit_id,data.model_dump())
        c.execute('INSERT INTO geo_locations VALUES(?,?,?,?,?) ON CONFLICT(org_id,unit_id) DO UPDATE SET latitude=excluded.latitude,longitude=excluded.longitude,source=excluded.source',(user['org_id'],unit_id,data.latitude,data.longitude,data.source))
    return {'unit_id':unit_id,**data.model_dump()}

@router.get('/spatial-portfolio')
def geography(year:int=Query(ge=1900,le=2200),country:str='',programme:str='',unit_id:str='',user=Depends(current_user)):
    report=executive(year,country,programme,unit_id,user)
    with connect() as c:
        ensure(c)
        locations={r['unit_id']:dict(r) for r in c.execute('SELECT l.unit_id,l.latitude,l.longitude,CASE WHEN g.latitude=l.latitude AND g.longitude=l.longitude THEN g.source ELSE "Legacy coordinate; source not recorded" END AS source FROM unit_locations l LEFT JOIN geo_locations g ON g.org_id=l.org_id AND g.unit_id=l.unit_id WHERE l.org_id=?',(user['org_id'],))}
    rows=[{**r,'location':locations.get(r['unit_id'])} for r in report['portfolio']]
    return {'year':year,'rows':rows,'options':report['options'],'annual':report['annual'],'mapped':sum(r['location'] is not None for r in rows),'unmapped':sum(r['location'] is None for r in rows),'note':'Approved annual reporting only. Points represent registered reporting units, not service sites or boundaries. Unmapped rows remain in totals.'}

@router.get('/spatial-portfolio/export')
def export(year:int=Query(ge=1900,le=2200),country:str='',programme:str='',unit_id:str='',user=Depends(current_user)):
    data=geography(year,country,programme,unit_id,user)
    out=io.StringIO(); w=csv.writer(out); w.writerow(['year','unit_id','country','programme','name','latitude','longitude','source','pregnancies_averted','cyp','maternal_deaths_averted','total_dalys_averted'])
    def safe(v): return "'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v
    for r in data['rows']:
        loc=r['location'] or {}; w.writerow([year,*[safe(r[k]) for k in ('unit_id','country','programme','name')],loc.get('latitude'),loc.get('longitude'),safe(loc.get('source')),*[r.get(k) for k in ('pregnancies_averted','cyp','maternal_deaths_averted','total_dalys_averted')]])
    return StreamingResponse(iter([out.getvalue()]),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=geography.csv'})
