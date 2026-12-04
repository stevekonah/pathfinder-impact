"""Explicit geographic coordinates and offline DHIS2 data-value validation."""
import math,re
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from .security import connect,current_user,require,audit
router=APIRouter(prefix='/api/v5',tags=['Integration'])
class Location(BaseModel):
    unit_id:str
    latitude:float=Field(ge=-90,le=90,allow_inf_nan=False)
    longitude:float=Field(ge=-180,le=180,allow_inf_nan=False)
def ensure(c):
    c.execute('CREATE TABLE IF NOT EXISTS unit_locations(org_id TEXT,unit_id TEXT,latitude REAL,longitude REAL,PRIMARY KEY(org_id,unit_id))')
@router.put('/geography')
def location(data:Location,user=Depends(require('org_admin'))):
    with connect() as c:
        ensure(c)
        if not c.execute('SELECT 1 FROM org_units WHERE org_id=? AND id=? AND active=1',(user['org_id'],data.unit_id)).fetchone(): raise HTTPException(404,'Unit not found.')
        c.execute('INSERT OR REPLACE INTO unit_locations VALUES(?,?,?,?)',(user['org_id'],data.unit_id,data.latitude,data.longitude)); audit(c,user,'update','location',data.unit_id,data.model_dump())
    return data.model_dump()
@router.get('/geography')
def geography(user=Depends(current_user)):
    with connect() as c:
        ensure(c); rows=c.execute('SELECT u.id,u.name,u.unit_type,l.latitude,l.longitude FROM unit_locations l JOIN org_units u ON u.id=l.unit_id AND u.org_id=l.org_id WHERE l.org_id=? AND u.active=1',(user['org_id'],)).fetchall()
    return {'type':'FeatureCollection','features':[{'type':'Feature','geometry':{'type':'Point','coordinates':[r['longitude'],r['latitude']]},'properties':{'id':r['id'],'name':r['name'],'unit_type':r['unit_type']}} for r in rows]}
class DataValue(BaseModel):
    dataElement:str=Field(pattern=r'^[A-Za-z][A-Za-z0-9]{10}$')
    orgUnit:str=Field(pattern=r'^[A-Za-z][A-Za-z0-9]{10}$')
    period:str=Field(pattern=r'^\d{4}(0[1-9]|1[0-2])?$')
    value:float=Field(ge=0,allow_inf_nan=False)
class Batch(BaseModel):
    dataValues:list[DataValue]=Field(min_length=1,max_length=10000)
@router.post('/dhis2/preview')
def preview(data:Batch,user=Depends(require('org_admin','mel_officer'))):
    keys=[(v.dataElement,v.orgUnit,v.period) for v in data.dataValues]
    if len(keys)!=len(set(keys)): raise HTTPException(422,'Duplicate data element, organisation unit and period.')
    return {'count':len(keys),'dataValues':[v.model_dump() for v in data.dataValues],'note':'Offline validation only; no mapping, persistence or external transmission.'}
