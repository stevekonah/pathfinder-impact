from __future__ import annotations
import json, os, sqlite3, uuid, io
from contextvars import ContextVar
from contextlib import contextmanager
from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from impact_v5 import security
from datetime import datetime, timezone
from typing import Dict, List, Optional
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from impact_v4.engine import Setup, MethodInput, run_model
from impact_v5.security import router as v5_router

ROOT=os.path.dirname(os.path.abspath(__file__)); DB=os.path.join(ROOT,'data','impact_v4.sqlite3')
os.makedirs(os.path.dirname(DB),exist_ok=True); os.makedirs(os.path.join(ROOT,'exports'),exist_ok=True)
app=FastAPI(title='Pathfinder IMPACT V5 Foundation',version='5.2.0-final-uat',description='Input-driven family planning impact estimation engine with explicit assumption governance.')
app.mount('/static',StaticFiles(directory=os.path.join(ROOT,'static')),name='static')
app.include_router(v5_router)
from impact_v5.performance import router as performance_router
app.include_router(performance_router)
from impact_v5.analytics import router as analytics_router
app.include_router(analytics_router)
from impact_v5.scope import router as scope_router, SCOPED
app.include_router(scope_router)
from impact_v5.integrations import router as integration_router
app.include_router(integration_router)
from impact_v5.context import router as context_router
app.include_router(context_router)
from impact_v5.executive import router as executive_router
app.include_router(executive_router)
from impact_v5.trends import router as trends_router
app.include_router(trends_router)
from impact_v5.target_dashboard import router as target_dashboard_router
app.include_router(target_dashboard_router)
from impact_v5.finance_dashboard import router as finance_dashboard_router
app.include_router(finance_dashboard_router)
from impact_v5.scenarios import router as scenario_router
app.include_router(scenario_router)
from impact_v5.geography import router as geography_router
app.include_router(geography_router)
from impact_v5.scientific_preview import router as scientific_preview_router
app.include_router(scientific_preview_router)
from impact_v5.mortality_preview import router as mortality_preview_router
app.include_router(mortality_preview_router)
from impact_v5.survival_preview import router as survival_preview_router
app.include_router(survival_preview_router)
from impact_v5.abortion_health import router as abortion_health_router
app.include_router(abortion_health_router)
from impact_v5.research_profiles import router as research_profiles_router
app.include_router(research_profiles_router)
from impact_v5.cost_engine import router as cost_router
app.include_router(cost_router)
from impact_v5.unified_engine import router as unified_router
app.include_router(unified_router)
from impact_v5.quick_analysis import router as quick_router
app.include_router(quick_router)
from impact_v5.national_planning import router as national_planning_router
app.include_router(national_planning_router)
from impact_v5.organisation_planning import router as organisation_planning_router
app.include_router(organisation_planning_router)
from impact_v5.market_planning import router as market_planning_router
app.include_router(market_planning_router)
from impact_v5.planning_data import router as planning_data_router
app.include_router(planning_data_router)
from impact_v5.planning_workflow import router as planning_workflow_router
app.include_router(planning_workflow_router)
from impact_v5.context_versions import router as context_versions_router
app.include_router(context_versions_router)

_tenant = ContextVar("tenant", default=None)

def db():
    user = _tenant.get()
    path = DB if user is None else security.DB_PATH + ".profiles-" + user["org_id"] + ".sqlite3"
    con=sqlite3.connect(path); con.execute('CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, name TEXT NOT NULL, country TEXT, created_at TEXT, payload TEXT, results TEXT)'); return con

class MethodModel(BaseModel):
    method_name:str
    category:str
    services:Dict[int,float]=Field(default_factory=dict)
    wastage_rate:float=0
    units_per_year:Optional[float]=None
    effectiveness:Optional[float]=None
    continuation:Optional[List[float]]=None
    duration_years:Optional[int]=None
    median_age:Optional[float]=None
    annual_survival:Optional[List[float]]=None
    adopter_share:float=1
    continuer_share:float=0
    provider_changer_share:float=0
    cyp_factor:Optional[float]=None
class SetupModel(BaseModel):
    comparison_pregnancy_rate:float=0.44
    abortion_share:Optional[float]=None
    miscarriages_per_abortion:Optional[float]=None
    miscarriages_per_late_pregnancy:Optional[float]=None
    stillbirth_rate_per_1000:Optional[float]=None
    national_mmr_by_year:Optional[Dict[int,float]]=None
    unsafe_abortion_share:Optional[float]=None
    unsafe_abortion_mmr_ratio:Optional[float]=None
    safe_abortion_mortality_per_100000:float=2.0
    maternal_yll_per_death:Optional[float]=None
    maternal_yld_to_yll_ratio:Optional[float]=None
    pbi_deaths_per_birth:Optional[float]=None
    pbi_yll_per_death:Optional[float]=None
class RunRequest(BaseModel):
    project_name:str='Untitled project'; country:str=''; start_year:int; end_year:int
    setup:SetupModel; methods:List[MethodModel]

@app.get('/',response_class=HTMLResponse)
def home():
    if os.getenv('IMPACT_LEGACY_LOCAL') == '1':
        with open(os.path.join(ROOT,'static','index.html'),encoding='utf-8') as f:return f.read()
    return RedirectResponse('/v5')
@app.get('/v5',response_class=HTMLResponse)
def v5_console():
    with open(os.path.join(ROOT,'static','v5_console.html'),encoding='utf-8') as f:return HTMLResponse(f.read(), headers={'Cache-Control':'no-store'})

@app.get('/api/health')
def health(): return {'status':'ok','application':'Pathfinder IMPACT','version':'5.2.0-final-uat','engine':'input-driven','v5_services':'organisation-security,targets,finance,issues,audit'}
@app.get('/api/method-categories')
def categories(): return {'categories':['short_term','lapm','permanent'],'definitions':{'short_term':'Annual service units divided by units required for one year of coverage.','lapm':'Cohort continuation curve with average start/end users per year.','permanent':'Survival-traced cohort with age-out at 50.'}}
@app.post('/api/calculate')
def calculate(req:RunRequest):
    try:
        profile_snapshot=_apply_approved_profiles(req)
        result=run_model(Setup(**req.setup.model_dump()),[MethodInput(**m.model_dump()) for m in req.methods],req.start_year,req.end_year)
        pid=str(uuid.uuid4()); created=datetime.now(timezone.utc).isoformat()
        payload=req.model_dump(); payload['secondary_data_profiles']=profile_snapshot; con=db(); con.execute('INSERT INTO projects VALUES (?,?,?,?,?,?)',(pid,req.project_name,req.country,created,json.dumps(payload),json.dumps(result))); con.commit(); con.close()
        result['project']={'id':pid,'name':req.project_name,'country':req.country,'created_at':created}
        result['secondary_data_profiles']=profile_snapshot
        result['assumption_completeness']={'downstream_outcomes':result['outcomes_status'],'required_for_births':['abortion_share','miscarriages_per_abortion','miscarriages_per_late_pregnancy','stillbirth_rate_per_1000'],'required_for_maternal_deaths':['national_mmr_by_year','unsafe_abortion_share','unsafe_abortion_mmr_ratio'],'required_for_dalys':['maternal_yll_per_death','maternal_yld_to_yll_ratio','pbi_deaths_per_birth','pbi_yll_per_death']}
        return result
    except Exception as e: raise HTTPException(422,detail=str(e))
@app.get('/api/projects')
def projects():
    con=db(); rows=con.execute('SELECT id,name,country,created_at FROM projects ORDER BY created_at DESC').fetchall(); con.close()
    return [{'id':r[0],'name':r[1],'country':r[2],'created_at':r[3]} for r in rows]

@app.get('/api/templates/service-data.csv')
def service_data_template():
    from fastapi.responses import Response
    content='project_name,country,start_year,end_year,method_name,category,year,volume,wastage_rate,units_per_year,effectiveness,duration_years,median_age,adopter_share,continuer_share,provider_changer_share,cyp_factor\nExample programme,Uganda,2024,2026,Condoms,short_term,2024,98000,0,98,0.82,,,1,0,0,\n'
    return Response(content,media_type='text/csv',headers={'Content-Disposition':'attachment; filename=impact_service_data_template.csv'})

@app.post('/api/import-services')
async def import_services(file:UploadFile=File(...)):
    import csv,io
    try:
        raw=(await file.read()).decode('utf-8-sig')
        reader=csv.DictReader(io.StringIO(raw))
        required={'method_name','category','year','volume'}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError('CSV requires method_name, category, year and volume columns. Download the template for the full structure.')
        rows=[]; errors=[]
        for line,row in enumerate(reader,start=2):
            try:
                method=(row.get('method_name') or '').strip(); category=(row.get('category') or '').strip().lower()
                year=int(row.get('year','')); volume=float(row.get('volume',''))
                if not method: raise ValueError('method_name is blank')
                if category not in {'short_term','lapm','permanent'}: raise ValueError('category must be short_term, lapm or permanent')
                if volume<0: raise ValueError('volume cannot be negative')
                rows.append({**row,'method_name':method,'category':category,'year':year,'volume':volume})
            except Exception as exc: errors.append({'row':line,'error':str(exc)})
        # Duplicate method-year records are rejected to avoid silent aggregation.
        seen=set(); unique=[]
        for row in rows:
            key=(row['method_name'].lower(),row['year'])
            if key in seen: errors.append({'row':'multiple','error':f"Duplicate method/year record: {row['method_name']} / {row['year']}"})
            else: seen.add(key); unique.append(row)
        if errors: return {'status':'validation_errors','rows':unique,'errors':errors,'valid_count':len(unique)}
        return {'status':'validated','rows':unique,'valid_count':len(unique),'project_name':next((r.get('project_name') for r in unique if r.get('project_name')),''),'country':next((r.get('country') for r in unique if r.get('country')),''),'start_year':min(r['year'] for r in unique),'end_year':max(r['year'] for r in unique)}
    except Exception as exc: raise HTTPException(400,str(exc))

@app.post('/api/projects/compare')
def compare_projects(body:dict):
    ids=body.get('project_ids',[])
    if not isinstance(ids,list) or len(ids)<2 or len(ids)>6: raise HTTPException(400,'Select between 2 and 6 saved scenarios.')
    con=db(); out=[]
    for pid in ids:
        row=con.execute('SELECT id,name,country,payload,results FROM projects WHERE id=?',(pid,)).fetchone()
        if not row: continue
        _,name,country,payload,results=row; payload=json.loads(payload); result=json.loads(results)
        annual=list(result.get('annual',{}).values())
        total=lambda key:sum(float(x.get(key) or 0) for x in annual)
        out.append({'id':pid,'name':name,'country':country,'start_year':payload.get('start_year'),'end_year':payload.get('end_year'),'method_count':len(payload.get('methods',[])),'users':total('users'),'pregnancies_averted':total('pregnancies_averted'),'incremental_pregnancies_averted':total('incremental_pregnancies_averted'),'births_averted':total('births_averted'),'maternal_deaths_averted':total('maternal_deaths_averted'),'cyp':total('cyp'),'outcomes_status':result.get('outcomes_status')})
    con.close()
    if len(out)<2: raise HTTPException(404,'At least two valid saved scenarios are required.')
    return {'scenarios':out,'note':'Totals are sums of annual calendar-year results for each scenario. Compare like-for-like periods and assumptions.'}

@app.post('/api/projects/compare/export')
def export_comparison(body:dict):
    ids=body.get('project_ids',[])
    if not isinstance(ids,list) or len(ids)<2 or len(ids)>6: raise HTTPException(400,'Select between 2 and 6 saved scenarios.')
    con=db(); wb=Workbook(); ws=wb.active; ws.title='Scenario Comparison'
    ws.append(['Pathfinder IMPACT V4.5 | Programme scenario comparison'])
    ws.append(['Measure','Scenario','Country','Start year','End year','Value'])
    measures=[('Users','users'),('Pregnancies averted','pregnancies_averted'),('Incremental pregnancies averted','incremental_pregnancies_averted'),('Births averted','births_averted'),('Maternal deaths averted','maternal_deaths_averted'),('CYPs','cyp')]
    for pid in ids:
        row=con.execute('SELECT name,country,payload,results FROM projects WHERE id=?',(pid,)).fetchone()
        if not row: continue
        name,country,payload,results=row; payload=json.loads(payload); result=json.loads(results)
        annual=list(result.get('annual',{}).values())
        for label,key in measures:
            ws.append([label,name,country,payload.get('start_year'),payload.get('end_year'),sum(float(x.get(key) or 0) for x in annual)])
    con.close()
    if ws.max_row<=2: raise HTTPException(404,'No valid saved scenarios found.')
    ws['A1'].font=Font(bold=True,size=14,color='FFFFFF'); ws['A1'].fill=PatternFill('solid',fgColor='17365D'); ws.merge_cells('A1:F1')
    for cell in ws[2]: cell.font=Font(bold=True,color='FFFFFF'); cell.fill=PatternFill('solid',fgColor='1F4E78'); cell.alignment=Alignment(wrap_text=True)
    ws.freeze_panes='A3'; ws.auto_filter.ref=f'A2:F{ws.max_row}'
    from openpyxl.utils import get_column_letter
    for idx,col in enumerate(ws.columns,start=1):
        letter=get_column_letter(idx); ws.column_dimensions[letter].width=min(max(max(len(str(c.value or '')) for c in col if c.__class__.__name__!='MergedCell')+2,14),38)
    note=wb.create_sheet('Interpretation Notes'); note.append(['Important interpretation notes']); note.append(['Totals are sums of annual calendar-year results for each scenario.']); note.append(['Compare like-for-like periods, country populations, service definitions and input assumptions.']); note.append(['This is a descriptive comparison, not a cost-effectiveness or value-for-money analysis.']); note.append(['Annual impact and service-lifespan impact are separate reporting views and must not be added together.'])
    for cell in note[1]: cell.font=Font(bold=True,color='FFFFFF'); cell.fill=PatternFill('solid',fgColor='1F4E78')
    note.column_dimensions['A'].width=110
    stream=io.BytesIO(); wb.save(stream); stream.seek(0)
    return StreamingResponse(stream,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="impact_export.xlsx"'})



# Portfolio intelligence: aggregates saved scenario snapshots without recalculating them.
REGION_MAP = {
    'West and Central Africa': {'Burkina Faso','Burundi','Democratic Republic of the Congo','DRC','Côte d’Ivoire',
        "Cote d'Ivoire",'Mali','Niger','Nigeria'},
    'East and Southern Africa': {'Ethiopia','Mozambique','Tanzania','Uganda','Kenya','Rwanda','Zambia','Malawi','South Sudan'},
    'South Asia': {'Bangladesh','India','Pakistan'},
    'North Africa and Middle East': {'Jordan','Egypt'}
}
def portfolio_region(country):
    c=(country or '').strip().casefold()
    for region,countries in REGION_MAP.items():
        if any(c==x.casefold() for x in countries): return region
    return 'Other / Unmapped'
def portfolio_record(row):
    pid,name,country,created,payload_json,result_json=row
    payload=json.loads(payload_json or '{}'); result=json.loads(result_json or '{}')
    annual=list((result.get('annual') or {}).values())
    def total(key): return sum(float(x.get(key) or 0) for x in annual)
    method_totals=[]
    for m in result.get('methods') or []:
        method_totals.append({'method':m.get('method_name') or 'Unspecified method',
            'category':m.get('category') or 'Unspecified',
            'service_lifespan_pregnancies_averted':float(m.get('service_lifespan_pregnancies_averted') or 0)})
    return {'id':pid,'programme':name,'country':country or 'Country not specified',
        'region':portfolio_region(country),'created_at':created,'start_year':payload.get('start_year'),
        'end_year':payload.get('end_year'),'method_count':len(payload.get('methods') or []),
        'users':total('users'),'pregnancies_averted':total('pregnancies_averted'),
        'incremental_pregnancies_averted':total('incremental_pregnancies_averted'),
        'births_averted':total('births_averted') if result.get('outcomes_status')=='calculated' else None,
        'maternal_deaths_averted':total('maternal_deaths_averted') if result.get('outcomes_status')=='calculated' else None,
        'cyp':total('cyp'),'outcomes_status':result.get('outcomes_status') or 'not_calculated',
        'methods':method_totals}

def aggregate_portfolio(records):
    def aggregate(key,label):
        groups={}
        for r in records:
            name=r.get(key) or 'Unspecified'; g=groups.setdefault(name,{'name':name,'scenarios':0,'programme_names':set(),'countries':set(),'users':0.0,'pregnancies_averted':0.0,'incremental_pregnancies_averted':0.0,'births_averted':0.0,'births_available':True,'maternal_deaths_averted':0.0,'deaths_available':True,'cyp':0.0})
            g['scenarios']+=1; g['programme_names'].add(r['programme']); g['countries'].add(r['country'])
            for metric in ['users','pregnancies_averted','incremental_pregnancies_averted','cyp'] : g[metric]+=r.get(metric) or 0
            if r.get('births_averted') is None:g['births_available']=False
            else:g['births_averted']+=r['births_averted']
            if r.get('maternal_deaths_averted') is None:g['deaths_available']=False
            else:g['maternal_deaths_averted']+=r['maternal_deaths_averted']
        out=[]
        for g in groups.values():
            g['countries']=len(g['countries']); g['programmes']=len(g.pop('programme_names')); g['births_averted']=g['births_averted'] if g.pop('births_available') else None
            g['maternal_deaths_averted']=g['maternal_deaths_averted'] if g.pop('deaths_available') else None
            out.append(g)
        return sorted(out,key=lambda x:x['pregnancies_averted'],reverse=True)
    method_groups={}
    for r in records:
        for m in r['methods']:
            k=m['method']; g=method_groups.setdefault(k,{'method':k,'category':m['category'],'scenarios':0,'service_lifespan_pregnancies_averted':0.0})
            g['scenarios']+=1; g['service_lifespan_pregnancies_averted']+=m['service_lifespan_pregnancies_averted']
    return {'regions':aggregate('region','Region'),'countries':aggregate('country','Country'),
        'programmes':aggregate('programme','Programme'),
        'methods':sorted(method_groups.values(),key=lambda x:x['service_lifespan_pregnancies_averted'],reverse=True)}

@app.get('/api/portfolio')
def portfolio(region: str='All', country: str='All', programme: str='All'):
    con=db(); rows=con.execute('SELECT id,name,country,created_at,payload,results FROM projects ORDER BY created_at DESC').fetchall(); con.close()
    records=[portfolio_record(r) for r in rows]
    if region!='All': records=[r for r in records if r['region']==region]
    if country!='All': records=[r for r in records if r['country']==country]
    if programme!='All': records=[r for r in records if r['programme']==programme]
    totals={k:sum((r.get(k) or 0) for r in records) for k in ['users','pregnancies_averted','incremental_pregnancies_averted','cyp']}
    totals['births_averted']=sum(r['births_averted'] or 0 for r in records) if records and all(r['births_averted'] is not None for r in records) else None
    totals['maternal_deaths_averted']=sum(r['maternal_deaths_averted'] or 0 for r in records) if records and all(r['maternal_deaths_averted'] is not None for r in records) else None
    agg=aggregate_portfolio(records)
    return {'filters':{'region':region,'country':country,'programme':programme},'scenario_count':len(records),
        'country_count':len(set(r['country'] for r in records)),'region_count':len(set(r['region'] for r in records)),
        'totals':totals,**agg,'records':[{k:v for k,v in r.items() if k!='methods'} for r in records],
        'method_note':'Method contribution is service-lifespan pregnancies averted, shown separately from annual calendar-year portfolio totals.',
        'aggregation_note':'This dashboard aggregates saved scenario calculations. If multiple saved scenarios represent alternative versions of the same programme, they are all counted. Filter and interpret accordingly; avoid summing overlapping or superseded scenarios. Regional groupings are an initial geographic classification, not an approved Pathfinder organisational region mapping.'}

@app.get('/api/portfolio/export')
def export_portfolio(region: str='All', country: str='All', programme: str='All'):
    data=portfolio(region,country,programme); wb=Workbook(); ws=wb.active; ws.title='Portfolio Summary'
    ws.append(['Pathfinder IMPACT | Programme Portfolio Dashboard']); ws.append(['Saved scenarios',data['scenario_count']]); ws.append(['Countries',data['country_count']]); ws.append(['Regions',data['region_count']])
    ws.append(['Measure','Portfolio total'])
    for label,key in [('Users','users'),('Pregnancies averted','pregnancies_averted'),('Incremental pregnancies averted','incremental_pregnancies_averted'),('Births averted','births_averted'),('Maternal deaths averted','maternal_deaths_averted'),('CYPs','cyp')]: ws.append([label,data['totals'].get(key)])
    for sheet,key in [('Regional Performance','regions'),('Country Performance','countries'),('Programme Performance','records'),('Method Contribution','methods')]:
        sh=wb.create_sheet(sheet); rows=data[key]
        if key=='records': headers=['Programme','Country','Region','Start year','End year','Users','Pregnancies averted','Incremental pregnancies','Births averted','Maternal deaths averted','CYPs','Outcome status']; sh.append(headers)
        elif key=='methods': sh.append(['Method','Category','Saved scenarios','Service-lifespan pregnancies averted'])
        else: sh.append(['Name','Saved scenarios','Distinct programmes','Countries','Users','Pregnancies averted','Incremental pregnancies','Births averted','Maternal deaths averted','CYPs'])
        for r in rows:
            if key=='records': sh.append([r['programme'],r['country'],r['region'],r['start_year'],r['end_year'],r['users'],r['pregnancies_averted'],r['incremental_pregnancies_averted'],r['births_averted'],r['maternal_deaths_averted'],r['cyp'],r['outcomes_status']])
            elif key=='methods': sh.append([r['method'],r['category'],r['scenarios'],r['service_lifespan_pregnancies_averted']])
            else: sh.append([r['name'],r['scenarios'],r['programmes'],r['countries'],r['users'],r['pregnancies_averted'],r['incremental_pregnancies_averted'],r['births_averted'],r['maternal_deaths_averted'],r['cyp']])
    notes=wb.create_sheet('Read Me and Caveats'); notes.append(['Portfolio dashboard interpretation and limitations']); notes.append(['Portfolio totals aggregate saved scenario calculations. Alternative, duplicate, overlapping or superseded scenarios are all counted unless filtered out.']); notes.append(['Annual portfolio measures sum calendar-year results. Do not add service-lifespan method contribution totals to annual portfolio totals.']); notes.append(['Births and maternal deaths are included only when every scenario in the selected portfolio has the corresponding outcome estimates calculated.']); notes.append(['Regional groupings are an initial geographic classification in main.py, not an approved Pathfinder organisational region mapping. Confirm the mapping before official leadership use.']); notes.append(['This is a descriptive impact portfolio view, not a cost-effectiveness or value-for-money analysis.']);
    for sh in wb.worksheets:
        sh.freeze_panes='A2'; sh.auto_filter.ref=sh.dimensions
        for cell in sh[1]: cell.font=Font(bold=True,color='FFFFFF'); cell.fill=PatternFill('solid',fgColor='17365D')
        for col in sh.columns:
            letter=col[0].column_letter; sh.column_dimensions[letter].width=min(34,max(14,max(len(str(c.value or '')) for c in col)+2))
    stream=io.BytesIO(); wb.save(stream); stream.seek(0)
    return StreamingResponse(stream,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="impact_export.xlsx"'})


@app.get('/api/projects/{project_id}')
def project(project_id:str):
    con=db(); row=con.execute('SELECT payload,results FROM projects WHERE id=?',(project_id,)).fetchone(); con.close()
    if not row: raise HTTPException(404,'Project not found')
    return {'input':json.loads(row[0]),'results':json.loads(row[1])}
@app.get('/api/projects/{project_id}/export')
def export(project_id:str):
    con=db(); row=con.execute('SELECT name,country,payload,results FROM projects WHERE id=?',(project_id,)).fetchone(); con.close()
    if not row: raise HTTPException(404,'Project not found')
    name,country,payload,results=row; payload=json.loads(payload); result=json.loads(results)
    wb=Workbook(); ws=wb.active; ws.title='Annual Results'; ws.append(['Pathfinder IMPACT V4 | Annual impact']); ws.append(['Project',name]); ws.append(['Country',country]); ws.append(['Year','Users','Pregnancies averted','Births averted','Maternal deaths averted','Total DALYs averted','Incremental pregnancies averted','CYPs','Incremental CYPs'])
    for y,v in result['annual'].items(): ws.append([int(y),v.get('users'),v.get('pregnancies_averted'),v.get('births_averted'),v.get('maternal_deaths_averted'),v.get('total_dalys_averted'),v.get('incremental_pregnancies_averted'),v.get('cyp'),v.get('incremental_cyp')])
    for c in ws[1]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='17365D')
    for c in ws[4]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='1F4E78'); c.alignment=Alignment(wrap_text=True)
    ws.freeze_panes='A5'; ws.auto_filter.ref=f'A4:I{ws.max_row}'
    wa=wb.create_sheet('Inputs & Assumptions'); wa.append(['Input','Value']); wa.append(['Project',name]); wa.append(['Country',country]); wa.append(['Start year',payload['start_year']]); wa.append(['End year',payload['end_year']])
    for k,v in payload['setup'].items(): wa.append([k,json.dumps(v) if isinstance(v,dict) else v])
    if payload.get('secondary_data_profiles'):
        wp=wb.create_sheet('Secondary Data Versions'); wp.append(['Profile ID','Scope','Country','Profile','Version','Approved at','Approved by'])
        for p in payload['secondary_data_profiles']: wp.append([p.get('profile_id'),p.get('scope'),p.get('country'),p.get('profile_name'),p.get('version'),p.get('approved_at'),p.get('approved_by')])
    wl=wb.create_sheet('Service Lifespan')
    wl.append(['Service year','Method','Protected year','Annual users in cohort','Pregnancies averted in cohort'])
    for method_name, cohorts in result['service_lifespan'].items():
        for service_year, cohort in cohorts.items():
            if isinstance(cohort, list):
                for item in cohort:
                    wl.append([int(service_year),method_name,item['year'],item['users'],item['pregnancies_averted']])
            else:
                wl.append([int(service_year),method_name,int(service_year),cohort['users'],cohort['pregnancies_averted']])
    wm=wb.create_sheet('Method Inputs'); wm.append(['Method','Category','Year','Service units','Wastage','Units/year','Effectiveness','Duration','Median age','CCR curve','Survival curve','Adopter','Continuer','Provider changer','CYP factor'])
    for m in payload['methods']:
        for y,vol in m['services'].items(): wm.append([m['method_name'],m['category'],int(y),vol,m['wastage_rate'],m['units_per_year'],m['effectiveness'],m['duration_years'],m['median_age'],json.dumps(m['continuation']),json.dumps(m['annual_survival']),m['adopter_share'],m['continuer_share'],m['provider_changer_share'],m.get('cyp_factor')])
    for sheet in [wa,wl,wm]:
        sheet.freeze_panes='A2'
        for cell in sheet[1]: cell.font=Font(bold=True,color='FFFFFF'); cell.fill=PatternFill('solid',fgColor='1F4E78'); cell.alignment=Alignment(wrap_text=True)
        for col in sheet.columns:
            letter=col[0].column_letter
            sheet.column_dimensions[letter].width=min(max(max(len(str(c.value or '')) for c in col)+2,14),38)
    stream=io.BytesIO(); wb.save(stream); stream.seek(0)
    return StreamingResponse(stream,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="impact_export.xlsx"'})
@app.post('/api/import-csv')
async def import_csv(file:UploadFile=File(...)):
    import csv,io
    try:
        rows=list(csv.DictReader(io.StringIO((await file.read()).decode('utf-8-sig'))))
        required={'project_name','country','method_name','category','year','volume'}
        if not rows or not required.issubset(rows[0]): raise ValueError(f'CSV must include columns: {sorted(required)}')
        return {'rows':rows,'row_count':len(rows),'status':'parsed_only','note':'Review and map assumption fields before calculation.'}
    except Exception as e: raise HTTPException(400,str(e))


@app.post('/api/tools/cpr')
def cpr_tool(data:dict):
    try:
        users=float(data['contraceptive_users']); wra=float(data['women_reproductive_age'])
        if users<0 or wra<=0 or users>wra: raise ValueError('Users must be non-negative and cannot exceed the WRA population; WRA population must be positive.')
        return {'cpr':users/wra,'cpr_percent':100*users/wra,'users':users,'women_reproductive_age':wra,'formula':'contraceptive_users / women_reproductive_age','note':'This simple calculator assumes users and WRA population use the same definition and reference date. It is not a substitute for the workbook national CPR pathway, which applies country-specific baseline and demographic inputs.'}
    except (KeyError,TypeError,ValueError) as e: raise HTTPException(422,detail=str(e))

@app.post('/api/tools/goal-check')
def goal_check(data:dict):
    try:
        baseline=float(data['baseline']); target=float(data['target']); current=float(data['current'])
        if not all(0<=x<=1 for x in (baseline,target,current)): raise ValueError('Baseline, target and current must be proportions from 0 to 1.')
        if target==baseline: progress=None; gap=0.0
        else: progress=(current-baseline)/(target-baseline); gap=target-current
        return {'baseline':baseline,'target':target,'current':current,'gap_percentage_points':gap*100,'progress_to_target_percent':None if progress is None else progress*100,'achieved':(current>=target if target>=baseline else current<=target),'formula':'(current - baseline) / (target - baseline)','note':'Progress is not capped at 0% or 100%; negative or above-100 values show movement relative to the target.'}
    except (KeyError,TypeError,ValueError) as e: raise HTTPException(422,detail=str(e))

@app.post('/api/tools/market-share')
def market_share_tool(data:dict):
    try:
        volumes={str(k):float(v) for k,v in data['method_volumes'].items()}
        if any(v<0 for v in volumes.values()): raise ValueError('Method volumes must be non-negative.')
        total=sum(volumes.values())
        if total<=0: raise ValueError('At least one method volume must be greater than zero.')
        return {'total_volume':total,'shares':{k:{'volume':v,'share':v/total,'share_percent':100*v/total} for k,v in volumes.items()},'formula':'method volume / total volume','note':'This is a service-volume mix, not a contraceptive prevalence or client market-share estimate. Use consistent units and period.'}
    except (KeyError,TypeError,ValueError,AttributeError) as e: raise HTTPException(422,detail=str(e))

# ---------------- Secondary data management centre ----------------
def ensure_data_tables():
    con=db()
    con.execute('''CREATE TABLE IF NOT EXISTS data_profiles (
        id TEXT PRIMARY KEY, scope TEXT NOT NULL, country TEXT NOT NULL DEFAULT '',
        profile_name TEXT NOT NULL, version INTEGER NOT NULL, status TEXT NOT NULL,
        payload TEXT NOT NULL, created_at TEXT NOT NULL, created_by TEXT NOT NULL DEFAULT '',
        approved_at TEXT, approved_by TEXT, change_note TEXT NOT NULL DEFAULT '')''')
    con.execute('''CREATE TABLE IF NOT EXISTS data_audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT, profile_id TEXT NOT NULL, action TEXT NOT NULL,
        actor TEXT NOT NULL, timestamp TEXT NOT NULL, details TEXT NOT NULL)''')
    con.commit(); con.close()

ensure_data_tables()

DATA_SCOPES={'global','country','method'}
DATA_KEY_MAP={
    'comparison_pregnancy_rate':'setup.comparison_pregnancy_rate',
    'abortion_share':'setup.abortion_share',
    'miscarriages_per_abortion':'setup.miscarriages_per_abortion',
    'miscarriages_per_late_pregnancy':'setup.miscarriages_per_late_pregnancy',
    'stillbirth_rate_per_1000':'setup.stillbirth_rate_per_1000',
    'unsafe_abortion_share':'setup.unsafe_abortion_share',
    'unsafe_abortion_mmr_ratio':'setup.unsafe_abortion_mmr_ratio',
    'maternal_yll_per_death':'setup.maternal_yll_per_death',
    'maternal_yld_to_yll_ratio':'setup.maternal_yld_to_yll_ratio',
    'pbi_deaths_per_birth':'setup.pbi_deaths_per_birth',
    'pbi_yll_per_death':'setup.pbi_yll_per_death',
    'units_per_year':'method.units_per_year','effectiveness':'method.effectiveness',
    'duration_years':'method.duration_years','median_age':'method.median_age',
    'cyp_factor':'method.cyp_factor','wastage_rate':'method.wastage_rate',
    'continuation':'method.continuation','annual_survival':'method.annual_survival'
}

def _profile_row(row):
    return {'id':row[0],'scope':row[1],'country':row[2],'profile_name':row[3],'version':row[4],
            'status':row[5],'data':json.loads(row[6]),'created_at':row[7],'created_by':row[8],
            'approved_at':row[9],'approved_by':row[10],'change_note':row[11]}

@app.get('/api/data/profiles')
def list_data_profiles(scope:Optional[str]=None,country:Optional[str]=None):
    con=db(); q='SELECT id,scope,country,profile_name,version,status,payload,created_at,created_by,approved_at,approved_by,change_note FROM data_profiles WHERE 1=1'; args=[]
    if scope: q+=' AND scope=?'; args.append(scope)
    if country: q+=' AND country=? COLLATE NOCASE'; args.append(country)
    q+=' ORDER BY created_at DESC'
    rows=con.execute(q,args).fetchall(); con.close(); return [_profile_row(r) for r in rows]

@app.post('/api/data/profiles')
def save_data_profile(data:dict):
    from impact_v5.reference_validation import validate
    validate(data, DATA_KEY_MAP)
    scope=str(data.get('scope','')).lower(); country=str(data.get('country','')).strip(); name=str(data.get('profile_name','')).strip(); actor=(_tenant.get() or {}).get('email') or str(data.get('actor','')).strip() or 'Unspecified user'
    items=data.get('data',[]); note=str(data.get('change_note','')).strip()
    if scope not in DATA_SCOPES: raise HTTPException(422,'Scope must be global, country or method.')
    if scope=='country' and not country: raise HTTPException(422,'Country is required for a country profile.')
    if not isinstance(items,list) or not items: raise HTTPException(422,'At least one data row is required.')
    keys=set()
    for i,item in enumerate(items,1):
        key=str(item.get('key','')).strip()
        identity=(key,str(item.get('method_name','')).strip().casefold() if scope=='method' else '')
        if not key or identity in keys: raise HTTPException(422,f'Row {i}: each data key must be present and unique within the profile.')
        keys.add(identity)
        if item.get('value') in (None,''): raise HTTPException(422,f'Row {i} ({key}): value is required; use 0 only when zero is the actual value.')
        try:
            if key=='national_mmr_by_year' and isinstance(item['value'],dict):
                {int(y):float(v) for y,v in item['value'].items()}
            elif isinstance(item['value'],list): [float(x) for x in item['value']]
            else: float(item['value'])
        except (TypeError,ValueError): raise HTTPException(422,f'Row {i} ({key}): value must be numeric, a numeric series, or a year-to-value object for national_mmr_by_year.')
        for field in ('unit','source','reference_year'):
            if not str(item.get(field,'')).strip(): raise HTTPException(422,f'Row {i} ({key}): {field} is required for traceability.')
        if key in {'comparison_pregnancy_rate','abortion_share','unsafe_abortion_share','effectiveness','wastage_rate'} and not isinstance(item['value'],list):
            if not 0<=float(item['value'])<=1: raise HTTPException(422,f'Row {i} ({key}): value must be between 0 and 1.')
        if key in {'continuation','annual_survival'} and isinstance(item['value'],list) and any(not 0<=float(v)<=1 for v in item['value']):
            raise HTTPException(422,f'Row {i} ({key}): all series values must be between 0 and 1.')
        if key in {'units_per_year','duration_years','cyp_factor','national_mmr_by_year','maternal_yll_per_death','maternal_yld_to_yll_ratio','pbi_deaths_per_birth','pbi_yll_per_death','stillbirth_rate_per_1000','miscarriages_per_abortion','miscarriages_per_late_pregnancy','unsafe_abortion_mmr_ratio'}:
            vals=item['value'].values() if key=='national_mmr_by_year' and isinstance(item['value'],dict) else ([item['value']] if not isinstance(item['value'],list) else item['value'])
            if any(float(v)<0 for v in vals): raise HTTPException(422,f'Row {i} ({key}): values cannot be negative.')
        if key=='units_per_year' and float(item['value'])<=0: raise HTTPException(422,f'Row {i} ({key}): units_per_year must be greater than zero.')
    con=db(); con.execute('BEGIN IMMEDIATE'); pid=str(uuid.uuid4()); version=1
    if data.get('parent_id'):
        parent=con.execute('SELECT scope,country,profile_name,version FROM data_profiles WHERE id=?',(data['parent_id'],)).fetchone()
        if not parent: con.close(); raise HTTPException(404,'Parent profile not found.')
        if (parent[0],parent[1])!=(scope,country): con.close(); raise HTTPException(422,'A new version must retain the same scope and country.')
        name=parent[2]
        version=con.execute('SELECT COALESCE(MAX(version),0)+1 FROM data_profiles WHERE scope=? AND country=? COLLATE NOCASE AND profile_name=?',(scope,country,name)).fetchone()[0]
    if not name: con.close(); raise HTTPException(422,'Profile name is required.')
    version=con.execute('SELECT COALESCE(MAX(version),0)+1 FROM data_profiles WHERE scope=? AND country=? COLLATE NOCASE AND profile_name=?',(scope,country,name)).fetchone()[0]
    if scope=='method' and any(not str(x.get('method_name','')).strip() for x in items): con.close(); raise HTTPException(422,'Method profiles require a method_name on each method-specific data row.')
    now=datetime.now(timezone.utc).isoformat(); payload=json.dumps(items)
    con.execute('INSERT INTO data_profiles VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',(pid,scope,country,name,version,'draft',payload,now,actor,None,None,note))
    con.execute('INSERT INTO data_audit(profile_id,action,actor,timestamp,details) VALUES (?,?,?,?,?)',(pid,'created_draft',actor,now,json.dumps({'version':version,'rows':len(items),'note':note})))
    con.commit(); con.close(); return {'id':pid,'version':version,'status':'draft','row_count':len(items)}

@app.post('/api/data/profiles/{profile_id}/approve')
def approve_data_profile(profile_id:str,data:dict):
    actor=(_tenant.get() or {}).get('email') or str(data.get('actor','')).strip() or 'Unspecified approver'; con=db(); con.execute('BEGIN IMMEDIATE')
    row=con.execute('SELECT scope,country,profile_name,version,status FROM data_profiles WHERE id=?',(profile_id,)).fetchone()
    if not row: con.close(); raise HTTPException(404,'Profile not found.')
    if row[4] not in ('draft','submitted'): con.close(); raise HTTPException(409,'Only draft or submitted profiles can be approved.')
    if row[4]=='submitted' and con.execute('SELECT created_by FROM data_profiles WHERE id=?',(profile_id,)).fetchone()[0]==actor: con.close(); raise HTTPException(409,'Independent reviewer required.')
    # Retire the prior approved profile for the same scope/country, preserving history.
    con.execute("UPDATE data_profiles SET status='superseded' WHERE scope=? AND country=? COLLATE NOCASE AND status='approved'",(row[0],row[1]))
    now=datetime.now(timezone.utc).isoformat(); con.execute("UPDATE data_profiles SET status='approved',approved_at=?,approved_by=? WHERE id=?",(now,actor,profile_id))
    con.execute('INSERT INTO data_audit(profile_id,action,actor,timestamp,details) VALUES (?,?,?,?,?)',(profile_id,'approved',actor,now,json.dumps({'scope':row[0],'country':row[1],'version':row[3]})))
    con.commit(); con.close(); return {'id':profile_id,'status':'approved','approved_at':now,'approved_by':actor}

@app.post('/api/data/profiles/{profile_id}/submit')
def submit_reference(profile_id:str):
    return reference_transition(profile_id,'draft','submitted')

@app.post('/api/data/profiles/{profile_id}/return')
def return_reference(profile_id:str):
    return reference_transition(profile_id,'submitted','returned')

def reference_transition(pid, before, after):
    actor=(_tenant.get() or {}).get('email','Local user')
    con=db()
    try:
        con.execute('BEGIN IMMEDIATE')
        row=con.execute('SELECT status,created_by FROM data_profiles WHERE id=?',(pid,)).fetchone()
        if not row: raise HTTPException(404,'Profile not found')
        if row[0]!=before: raise HTTPException(409,'Invalid transition')
        if after=='returned' and row[1]==actor: raise HTTPException(409,'Independent reviewer required')
        con.execute('UPDATE data_profiles SET status=? WHERE id=?',(after,pid))
        con.execute('INSERT INTO data_audit(profile_id,action,actor,timestamp,details) VALUES (?,?,?,?,?)',(pid,after,actor,datetime.now(timezone.utc).isoformat(),'{}'))
        con.commit()
        return {'id':pid,'status':after}
    finally: con.close()

@app.get('/api/data/profiles/{profile_id}')
def get_data_profile(profile_id:str):
    con=db(); row=con.execute('SELECT id,scope,country,profile_name,version,status,payload,created_at,created_by,approved_at,approved_by,change_note FROM data_profiles WHERE id=?',(profile_id,)).fetchone(); con.close()
    if not row: raise HTTPException(404,'Profile not found.')
    return _profile_row(row)

@app.get('/api/data/active')
def active_data(country:str=''):
    con=db(); rows=con.execute("SELECT id,scope,country,profile_name,version,status,payload,created_at,created_by,approved_at,approved_by,change_note FROM data_profiles WHERE status='approved' AND (scope='global' OR (scope='country' AND country=? COLLATE NOCASE) OR (scope='method' AND (country='' OR country=? COLLATE NOCASE))) ORDER BY CASE scope WHEN 'global' THEN 1 WHEN 'country' THEN 2 ELSE 3 END, CASE WHEN country='' THEN 0 ELSE 1 END, created_at, id",(country,country)).fetchall(); con.close()
    return [_profile_row(r) for r in rows]

@app.get('/api/data/template')
def data_template():
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill
    wb=Workbook(); ws=wb.active; ws.title='Secondary Data'
    ws.append(['scope','country','profile_name','key','value','unit','reference_year','source','effective_date','notes','method_name'])
    examples=[('global','','Global reference profile','comparison_pregnancy_rate','','proportion','','','','Enter verified value, reference year and source',''),('country','','Country reference profile','national_mmr_by_year','','deaths per 100,000 live births','','','', 'Enter year:value pairs, e.g. 2024:189,2025:180, with authoritative source',''),('method','','Method reference profile','cyp_factor','','CYP per service unit','','','','Enter approved method source and method name','')]
    for r in examples: ws.append(list(r))
    for c in ws[1]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='17365D')
    ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions
    for col in ws.columns: ws.column_dimensions[col[0].column_letter].width=24
    stream=io.BytesIO(); wb.save(stream); stream.seek(0)
    return StreamingResponse(stream,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="impact_export.xlsx"'})

@app.post('/api/data/import')
async def import_secondary_data(file:UploadFile=File(...)):
    import csv,io
    raw=await file.read(5*1024*1024+1)
    if len(raw)>5*1024*1024: raise HTTPException(413,'Import exceeds 5 MB')
    import hashlib
    digest=hashlib.sha256(raw).hexdigest()
    filename=(file.filename or '').lower()
    required=['scope','country','profile_name','key','value','unit','reference_year','source']
    try:
        if filename.endswith('.xlsx'):
            from openpyxl import load_workbook
            wb=load_workbook(io.BytesIO(raw),data_only=True,read_only=True); ws=wb['Secondary Data'] if 'Secondary Data' in wb.sheetnames else wb.active
            ws.reset_dimensions(); values=list(__import__('itertools').islice(ws.iter_rows(values_only=True),2002)); wb.close(); headers=[str(x).strip() if x is not None else '' for x in values[0]]; records=[dict(zip(headers,r)) for r in values[1:] if any(x is not None for x in r)]
        elif filename.endswith('.csv'):
            records=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
        else: raise ValueError('Upload an .xlsx or .csv file.')
        if len(records)>2000: raise ValueError('Maximum 2000 rows')
        missing=[x for x in required if x not in (records[0].keys() if records else [])]
        if missing: raise ValueError('Missing columns: '+', '.join(missing))
        groups={}
        for r in records:
            if r.get('value') in (None,''):
                if not str(r.get('source') or '').strip() and not str(r.get('reference_year') or '').strip(): continue
                raise ValueError('Missing value in populated import row')
            if not str(r.get('key') or '').strip(): raise ValueError('Missing parameter key')
            scope=str(r['scope']).strip().lower(); country=str(r.get('country') or '').strip(); name=str(r['profile_name']).strip()
            g=(scope,country,name); 
            key=str(r['key']).strip(); val=r['value']
            if key in {'continuation','annual_survival'} and isinstance(val,str) and not val.strip().startswith('['): val=[float(x.strip()) for x in val.split(',') if x.strip()]
            if key=='national_mmr_by_year' and isinstance(val,str) and ':' in val and not val.strip().startswith('{'): val={int(y.strip()):float(v.strip()) for y,v in (x.split(':',1) for x in val.split(',') if ':' in x)}
            groups.setdefault(g,[]).append({'key':key,'value':val,'unit':str(r['unit']),'reference_year':str(r['reference_year']),'source':str(r['source']),'effective_date':str(r.get('effective_date') or ''),'notes':str(r.get('notes') or ''),'method_name':str(r.get('method_name') or ''),'import_sha256':digest,'import_filename':file.filename})
        if not groups: raise ValueError('No data rows found.')
        from impact_v5.reference_validation import validate
        previews=[validate({'scope':g[0],'country':g[1],'profile_name':g[2],'data':v,'row_count':len(v)},DATA_KEY_MAP) for g,v in groups.items()]
        return {'status':'parsed_for_review','sha256':digest,'groups':previews, 'note':'Import is not active until each profile is saved as a draft and explicitly approved.'}
    except HTTPException: raise
    except Exception as e: raise HTTPException(400,str(e))

@app.get('/api/data/audit')
def data_audit(profile_id:Optional[str]=None):
    con=db(); q='SELECT profile_id,action,actor,timestamp,details FROM data_audit'; args=[]
    if profile_id: q+=' WHERE profile_id=?'; args.append(profile_id)
    q+=' ORDER BY timestamp DESC'; rows=con.execute(q,args).fetchall(); con.close()
    return [{'profile_id':r[0],'action':r[1],'actor':r[2],'timestamp':r[3],'details':json.loads(r[4])} for r in rows]

@app.get('/api/data/profiles/{profile_id}/export')
def export_data_profile(profile_id:str):
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill
    con=db(); row=con.execute('SELECT scope,country,profile_name,version,status,payload,created_at,created_by,approved_at,approved_by,change_note FROM data_profiles WHERE id=?',(profile_id,)).fetchone(); con.close()
    if not row: raise HTTPException(404,'Profile not found.')
    scope,country,name,version,status,payload,created,creator,approved,approver,note=row
    wb=Workbook(); ws=wb.active; ws.title='Secondary Data'
    ws.append(['scope','country','profile_name','key','value','unit','reference_year','source','effective_date','notes','method_name'])
    for d in json.loads(payload):
        value=d.get('value')
        if isinstance(value,(dict,list)): value=json.dumps(value)
        ws.append([scope,country,name,d.get('key'),value,d.get('unit'),d.get('reference_year'),d.get('source'),d.get('effective_date'),d.get('notes'),d.get('method_name')])
    meta=wb.create_sheet('Profile Metadata'); meta.append(['Field','Value'])
    for k,v in [('Version',version),('Status',status),('Created at',created),('Created by',creator),('Approved at',approved),('Approved by',approver),('Change note',note)]: meta.append([k,v])
    for sh in wb.worksheets:
        sh.freeze_panes='A2'
        for c in sh[1]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='17365D')
        for col in sh.columns: sh.column_dimensions[col[0].column_letter].width=25
    stream=io.BytesIO(); wb.save(stream); stream.seek(0)
    return StreamingResponse(stream,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="impact_export.xlsx"'})

@app.get('/api/data/dictionary')
def data_dictionary():
    return {'keys':[
        {'key':'comparison_pregnancy_rate','applies_to':'global or country','unit':'proportion','description':'Comparison pregnancy rate used by the model.'},
        {'key':'abortion_share','applies_to':'country','unit':'proportion','description':'Abortion share used in pregnancy outcome calculations.'},
        {'key':'miscarriages_per_abortion','applies_to':'country','unit':'ratio','description':'Miscarriages per abortion.'},
        {'key':'miscarriages_per_late_pregnancy','applies_to':'country','unit':'ratio','description':'Late miscarriage rate parameter.'},
        {'key':'stillbirth_rate_per_1000','applies_to':'country','unit':'per 1,000 births','description':'Stillbirth rate.'},
        {'key':'unsafe_abortion_share','applies_to':'country','unit':'proportion','description':'Share of abortions classified as unsafe.'},
        {'key':'unsafe_abortion_mmr_ratio','applies_to':'country','unit':'ratio','description':'Maternal mortality ratio adjustment associated with unsafe abortion.'},
        {'key':'national_mmr_by_year','applies_to':'country','unit':'deaths per 100,000 live births','description':'Year:value series, e.g. 2024:189,2025:180.'},
        {'key':'maternal_yll_per_death','applies_to':'country','unit':'years','description':'Years of life lost per maternal death.'},
        {'key':'maternal_yld_to_yll_ratio','applies_to':'country','unit':'ratio','description':'Maternal YLD to YLL ratio.'},
        {'key':'pbi_deaths_per_birth','applies_to':'country','unit':'deaths per birth','description':'Perinatal/infant deaths per birth parameter used in model.'},
        {'key':'pbi_yll_per_death','applies_to':'country','unit':'years','description':'Years of life lost per PBI death.'},
        {'key':'units_per_year','applies_to':'method','unit':'service units per user-year','description':'Service units needed for one year of coverage.'},
        {'key':'effectiveness','applies_to':'method','unit':'proportion','description':'Method effectiveness parameter.'},
        {'key':'duration_years','applies_to':'method','unit':'years','description':'Modelled method duration.'},
        {'key':'median_age','applies_to':'method','unit':'years','description':'Median age at service/procedure.'},
        {'key':'cyp_factor','applies_to':'method','unit':'CYP per service unit','description':'Couple-years of protection factor.'},
        {'key':'wastage_rate','applies_to':'method','unit':'proportion','description':'Service commodity wastage rate.'},
        {'key':'continuation','applies_to':'method','unit':'cumulative proportions','description':'Comma-separated cumulative continuation curve from year zero.'},
        {'key':'annual_survival','applies_to':'method','unit':'annual probabilities','description':'Comma-separated annual survival probabilities.'}
    ],'note':'The dictionary defines import keys and expected units. It does not supply or certify country-specific values.'}

def _apply_approved_profiles(req:RunRequest):
    """Apply approved global + matching country + method reference data to a new run.
    Approved reference data are authoritative for mapped keys; each used version is snapshotted."""
    con=db(); rows=con.execute("SELECT id,scope,country,profile_name,version,payload,approved_at,approved_by FROM data_profiles WHERE status='approved' AND (scope='global' OR (scope='country' AND country=? COLLATE NOCASE) OR (scope='method' AND (country='' OR country=? COLLATE NOCASE))) ORDER BY CASE scope WHEN 'global' THEN 1 WHEN 'country' THEN 2 ELSE 3 END, CASE WHEN country='' THEN 0 ELSE 1 END, created_at, id",(req.country,req.country)).fetchall(); con.close()
    snapshots=[]
    setup_map={'comparison_pregnancy_rate':'comparison_pregnancy_rate','abortion_share':'abortion_share','miscarriages_per_abortion':'miscarriages_per_abortion','miscarriages_per_late_pregnancy':'miscarriages_per_late_pregnancy','stillbirth_rate_per_1000':'stillbirth_rate_per_1000','unsafe_abortion_share':'unsafe_abortion_share','unsafe_abortion_mmr_ratio':'unsafe_abortion_mmr_ratio','maternal_yll_per_death':'maternal_yll_per_death','maternal_yld_to_yll_ratio':'maternal_yld_to_yll_ratio','pbi_deaths_per_birth':'pbi_deaths_per_birth','pbi_yll_per_death':'pbi_yll_per_death','national_mmr_by_year':'national_mmr_by_year'}
    method_map={'units_per_year':'units_per_year','effectiveness':'effectiveness','duration_years':'duration_years','median_age':'median_age','cyp_factor':'cyp_factor','wastage_rate':'wastage_rate','continuation':'continuation','annual_survival':'annual_survival'}
    for row in rows:
        pid,scope,country,name,version,payload,approved_at,approved_by=row; items=json.loads(payload); used=False
        for item in items:
            key=item.get('key'); value=item.get('value')
            if key in setup_map and scope in {'global','country'}:
                setattr(req.setup,setup_map[key],value); used=True
            elif key in method_map and scope=='method':
                target=str(item.get('method_name','')).strip().casefold()
                if not target: continue
                for method in req.methods:
                    if method.method_name.strip().casefold()==target:
                        setattr(method,method_map[key],value); used=True
        if used: snapshots.append({'profile_id':pid,'scope':scope,'country':country,'profile_name':name,'version':version,'approved_at':approved_at,'approved_by':approved_by,'data':items})
    return snapshots


# Original IMPACT 2.6 workbook reference library (read-only source snapshot)
_REFERENCE_PATH=os.path.join(ROOT,'data','original_impact_26_reference_library.json')
def _reference_library():
    if not os.path.exists(_REFERENCE_PATH):
        raise HTTPException(404,detail='Original IMPACT 2.6 reference library has not been imported.')
    with open(_REFERENCE_PATH,encoding='utf-8') as f:
        return json.load(f)

@app.get('/api/reference/library')
def reference_library_summary():
    lib=_reference_library()
    return {
        'metadata':lib.get('metadata',{}),
        'inventory':lib.get('inventory',[]),
        'imported_sheets':list(lib.get('sheets',{}).keys()),
        'sheet_count':len(lib.get('sheets',{})),
        'record_count':sum(len(v.get('rows',[])) for v in lib.get('sheets',{}).values())
    }

@app.get('/api/reference/sheets/{sheet_name}')
def reference_sheet(sheet_name:str):
    lib=_reference_library()
    sheet=lib.get('sheets',{}).get(sheet_name)
    if sheet is None:
        raise HTTPException(404,detail=f'Reference sheet not found: {sheet_name}')
    return {'sheet_name':sheet_name,'source':lib.get('metadata',{}).get('source_file'),'rows':sheet.get('rows',[])}

@app.get('/api/reference/download')
def download_reference_library():
    if not os.path.exists(_REFERENCE_PATH):
        raise HTTPException(404,detail='Original IMPACT 2.6 reference library has not been imported.')
    return FileResponse(_REFERENCE_PATH,media_type='application/json',filename='original_impact_26_reference_library.json')


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"): response.headers["Cache-Control"] = "no-store"
    return response

@app.middleware("http")
async def secure_legacy(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and request.headers.get("authorization"):
        try:
            actor=security.current_user(request.headers.get("authorization"))
            if actor["role"] in SCOPED and not path.startswith("/api/v5/scoped-workspace/") and not (request.method == "GET" and path.startswith("/api/v5/context/")) and not (request.method == "GET" and path in {"/api/v5/executive","/api/v5/executive-trends","/api/v5/executive-targets","/api/v5/executive-finance","/api/v5/spatial-portfolio","/api/v5/spatial-portfolio/export"}) and path not in {"/api/v5/me","/api/v5/auth/logout","/api/v5/auth/login","/api/v5/scoped-workspace"}:
                return JSONResponse({"detail":"Use the assigned-unit workspace; organisation-wide routes are restricted."},status_code=403)
        except HTTPException:
            pass
    if not path.startswith('/api/') or path.startswith('/api/v5/') or path == '/api/health':
        return await call_next(request)
    if os.getenv('IMPACT_LEGACY_LOCAL') == '1':
        return await call_next(request)
    try:
        user = security.current_user(request.headers.get('authorization'))
        if path.startswith('/api/data/') or path.startswith('/api/reference/'):
            if request.method != 'GET':
                roles = {'org_admin', 'approver'} if path.endswith(('/approve','/return')) else {'org_admin', 'mel_officer', 'programme_manager'}
                if user['role'] not in roles:
                    raise HTTPException(403, 'Role not authorised for reference data action.')
            token = _tenant.set(user)
            try:
                ensure_data_tables()
                return await call_next(request)
            finally:
                _tenant.reset(token)
        if path.startswith('/api/tools/') or path in ('/api/method-categories','/api/templates/service-data.csv','/api/import-services','/api/import-csv'):
            return await call_next(request)
        return JSONResponse({'detail':'Legacy project and portfolio routes retired; use /api/v5.'}, status_code=410)
    except HTTPException as exc:
        return JSONResponse({'detail':exc.detail},status_code=exc.status_code)

def resolve_v5_profiles(data, user):
    token = _tenant.set(user)
    try:
        ensure_data_tables()
        req = RunRequest.model_validate(data)
        snapshots = _apply_approved_profiles(req)
        return RunRequest.model_validate(req.model_dump()).model_dump(), snapshots
    finally:
        _tenant.reset(token)
