"""Read-only reconstruction of permanent-method cohorts from archived MSI life tables."""
import json, math
from contextlib import closing
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .context import archive_connection
from .security import require
from impact_v4.engine import fertility_discount
router=APIRouter(prefix='/api/v5/survival-preview')

def reconstruct(code, year, services, failure=0.0):
    if not math.isfinite(services) or services<0 or not 0<=failure<=1: raise ValueError('Invalid services or failure rate')
    with closing(archive_connection()) as db:
        def row(sheet,r):
            return {c:json.loads(v) for c,v in db.execute('select col,value from cells join sheets on sheet_id=id where name=? and row=?',(sheet,r))}
        matches=db.execute("select row from cells join sheets on sheet_id=id where name='All Country Natl Data_1' and col=2 and cast(value as real)=? and row>4",(code,)).fetchall()
        if len(matches)!=1: raise ValueError('Country reference not unique')
        ref=matches[0][0]; vals=row('All Country Natl Data_1',ref); age=float(vals[268]); family=vals[276]
        if not 15<=age<50: raise ValueError('Invalid median age')
        offsets={json.loads(a):int(json.loads(b)) for a,b in db.execute("select a.value,b.value from cells a join cells b on a.sheet_id=b.sheet_id and a.row=b.row join sheets s on a.sheet_id=s.id where s.name='px New' and a.col=14 and b.col=15 and a.row>=3")}
        offset=offsets[family]; users=services; result=[]
        for i in range(math.ceil(50-age)):
            y=year+i; a=age+i; col=86+y-1982
            if not 86<=col<=159: raise ValueError('Life expectancy year outside archive')
            e=float(vals[col]); lo=math.floor(e); hi=math.ceil(e)
            if not 20<=lo<=hi<=100: raise ValueError('Life expectancy outside life table')
            band=2+int((a-15)//5); r1=offset+1+lo-20; r2=offset+1+hi-20
            x=row('px New',r1); z=row('px New',r2)
            if x[1]!=lo or z[1]!=hi: raise ValueError('Life table row mismatch')
            p5=x[band]+(z[band]-x[band])*(e-lo)
            if not 0<=p5<=1: raise ValueError('Invalid survival probability')
            p=p5**.2; users*=p
            result.append(dict(year=y,age=a,life_expectancy=e,annual_survival=p,users=users,pregnancies_averted=users*(.44*fertility_discount(a)-failure),source_rows=[r1,r2],source_column=band))
    return dict(status='experimental_preview',country=vals[1],family=family,reference_row=ref,rows=result,notes='Linear interpolation of five-year survival probabilities; Excel lookup rounding not yet verified. Same female-equivalent model for male and female sterilisation. No approved results changed.')

class Request(BaseModel):
    country_code:int
    year:int=Field(ge=1982,le=2055)
    services:float=Field(ge=0)
    failure:float=Field(ge=0,le=1)

@router.post('')
def preview(data:Request,user=Depends(require('org_admin','mel_officer','approver'))):
    try: return reconstruct(data.country_code,data.year,data.services,data.failure)
    except (KeyError,ValueError,TypeError) as e: raise HTTPException(422,str(e))
