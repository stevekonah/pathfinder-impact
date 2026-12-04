"""Approved annual reporting, distinct from exploratory scenarios."""
import json, math
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .security import connect, current_user, require, audit, now
from fastapi.responses import StreamingResponse
from io import BytesIO
router=APIRouter(prefix='/api/v5',tags=['Performance'])
METRICS=('users','pregnancies_averted','incremental_pregnancies_averted','births_averted','maternal_deaths_averted','total_dalys_averted','cyp','incremental_cyp')

def ensure(c):
    c.execute('''CREATE TABLE IF NOT EXISTS reporting_selection(org_id TEXT NOT NULL,unit_id TEXT NOT NULL,programme TEXT NOT NULL,year INTEGER NOT NULL,scenario_id TEXT NOT NULL,approved_by TEXT NOT NULL,approved_at TEXT NOT NULL,PRIMARY KEY(org_id,unit_id,year))''')
class Selection(BaseModel):
    unit_id:str
    programme:str=Field(min_length=1,max_length=180)
    year:int=Field(ge=1900,le=2200)
    scenario_id:str

@router.post('/reporting-selection')
def select(data:Selection,user=Depends(require('org_admin','approver'))):
    with connect() as c:
        c.execute('BEGIN IMMEDIATE'); ensure(c); org=user['org_id']
        from .scope import ensure_reviews
        ensure_reviews(c)
        c.execute('CREATE TABLE IF NOT EXISTS scoped_scenarios(org_id TEXT,project_id TEXT PRIMARY KEY,unit_id TEXT NOT NULL)')
        scoped=c.execute('SELECT s.unit_id,r.status FROM scoped_scenarios s LEFT JOIN scenario_reviews r ON r.project_id=s.project_id AND r.org_id=s.org_id WHERE s.org_id=? AND s.project_id=?',(org,data.scenario_id)).fetchone()
        if scoped and (scoped['unit_id']!=data.unit_id or scoped['status']!='approved'): raise HTTPException(409,'Scoped scenario must be approved and assigned to this reporting unit.')
        unit=c.execute('SELECT unit_type FROM org_units WHERE id=? AND org_id=? AND active=1',(data.unit_id,org)).fetchone()
        if not unit or unit['unit_type'] not in ('programme','project'): raise HTTPException(400,'Select a programme or project unit.')
        row=c.execute('SELECT results FROM v5_projects WHERE id=? AND org_id=?',(data.scenario_id,org)).fetchone()
        if not row: raise HTTPException(404,'Scenario not found.')
        if str(data.year) not in json.loads(row['results']).get('annual',{}): raise HTTPException(400,'Scenario does not contain this reporting year.')
        existing=c.execute('SELECT programme FROM reporting_selection WHERE org_id=? AND unit_id=? AND year=?',(org,data.unit_id,data.year)).fetchone()
        if existing and existing['programme']!=data.programme: raise HTTPException(409,'Reporting unit already assigned to another programme.')
        other=c.execute('SELECT 1 FROM reporting_selection WHERE org_id=? AND scenario_id=? AND year=? AND (unit_id<>? OR programme<>?)',(org,data.scenario_id,data.year,data.unit_id,data.programme)).fetchone()
        if other: raise HTTPException(409,'Scenario already selected for another reporting unit.')
        # Reject overlapping ancestor and descendant selections.
        parents={r['id']:r['parent_id'] for r in c.execute('SELECT id,parent_id FROM org_units WHERE org_id=?',(org,))}
        def ancestors(uid):
            seen=set()
            while parents.get(uid) and parents[uid] not in seen:
                uid=parents[uid]; seen.add(uid)
            return seen
        for r in c.execute('SELECT unit_id FROM reporting_selection WHERE org_id=? AND year=?',(org,data.year)):
            uid=r['unit_id']
            if uid in ancestors(data.unit_id) or data.unit_id in ancestors(uid): raise HTTPException(409,'Overlapping parent and child reporting selections.')
        c.execute('INSERT OR REPLACE INTO reporting_selection VALUES(?,?,?,?,?,?,?)',(org,data.unit_id,data.programme,data.year,data.scenario_id,user['id'],now()))
        audit(c,user,'approve','reporting_selection',data.scenario_id,data.model_dump())
    return data.model_dump()

@router.get('/performance')
def performance(year:int,user=Depends(current_user)):
    with connect() as c:
        ensure(c); org=user['org_id']
        selections=[dict(r) for r in c.execute('SELECT s.*,p.name,p.results FROM reporting_selection s JOIN v5_projects p ON p.id=s.scenario_id AND p.org_id=s.org_id WHERE s.org_id=? AND s.year=?',(org,year))]
        lookup={(r['unit_id'],r['programme']):json.loads(r['results'])['annual'][str(year)] for r in selections}
        parents={r["id"]:r["parent_id"] for r in c.execute("SELECT id,parent_id FROM org_units WHERE org_id=?",(org,))}
        def under(child,root):
            seen=set()
            while child is not None and child not in seen:
                if child==root: return True
                seen.add(child); child=parents.get(child)
            return False
        targets=[]
        for r in c.execute('SELECT * FROM targets WHERE org_id=? AND year=?',(org,year)):
            d=dict(r); vals=[v.get(r['indicator']) for (uid,programme),v in lookup.items() if programme==r['programme'] and under(uid,r['unit_id'])]; a=sum(vals) if vals and all(v is not None for v in vals) else None; d.update(achievement=a,variance=None if a is None else a-r['target'],achievement_pct=None if a is None or not r['target'] else 100*a/r['target']); targets.append(d)
        finance=[]
        if user['role'] in ('org_admin','platform_admin','finance_officer','executive_viewer','regional_admin','country_manager'):
            for r in c.execute('SELECT unit_id,programme,currency,SUM(budget) budget,SUM(actual) actual,SUM(commitments) commitments FROM finance WHERE org_id=? AND year=? GROUP BY unit_id,programme,currency',(org,year)):
                d=dict(r); a=lookup.get((r['unit_id'],r['programme']),{}); d['utilisation_pct']=100*r['actual']/r['budget'] if r['budget'] else None
                for k in ('pregnancies_averted','incremental_pregnancies_averted','cyp'):
                    d['cost_per_'+k]=r['actual']/a[k] if a.get(k,0)>0 else None
                finance.append(d)
        for r in selections: r.pop('results'); r.pop('org_id')
        totals={k:sum(a[k] for a in lookup.values()) if lookup and all(k in a for a in lookup.values()) else None for k in METRICS}
    return dict(year=year,selections=selections,targets=targets,finance=finance,annual_totals=totals,note='Approved annual scenarios only. Targets roll up matching programme descendants; financial records use exact unit match; missing outcomes remain unavailable. Currency groups are not combined.')

@router.get('/scenario-export/{scenario_id}')
def export(scenario_id:str,user=Depends(current_user)):
    with connect() as c:
        row=c.execute('SELECT name,payload,results FROM v5_projects WHERE org_id=? AND id=?',(user['org_id'],scenario_id)).fetchone()
        if not row: raise HTTPException(404,'Scenario not found.')
        audit(c,user,'export','scenario',scenario_id)
    from openpyxl import Workbook
    wb=Workbook(); ws=wb.active; ws.title='Annual impact'; ws.append(['Year',*METRICS])
    result=json.loads(row['results'])
    for y,a in result['annual'].items(): ws.append([int(y),*[a.get(k) for k in METRICS]])
    ws.freeze_panes='B2'; meta=wb.create_sheet('Assumptions'); meta.append(['Input snapshot (JSON chunks)'])
    for i in range(0,len(row['payload']),30000): meta.append([row['payload'][i:i+30000]])
    stream=BytesIO(); wb.save(stream); stream.seek(0)
    return StreamingResponse(stream,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="impact-scenario.xlsx"'})
