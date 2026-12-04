"""Fail-closed scoped workspace; existing organisation-wide roles remain explicit."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .security import connect, current_user, require, audit
router=APIRouter(prefix='/api/v5',tags=['Scoped governance'])
SCOPED={'regional_admin','country_manager','programme_manager'}
def ensure(c):
    c.execute('CREATE TABLE IF NOT EXISTS user_scopes(org_id TEXT NOT NULL,user_id TEXT NOT NULL,unit_id TEXT NOT NULL,PRIMARY KEY(org_id,user_id,unit_id))')
def allowed(c,user):
    ensure(c)
    rows=c.execute('SELECT id,parent_id FROM org_units WHERE org_id=? AND active=1',(user['org_id'],)).fetchall()
    ids={r['id'] for r in rows}
    if user['role'] not in SCOPED: return ids
    roots={r[0] for r in c.execute('SELECT unit_id FROM user_scopes WHERE org_id=? AND user_id=?',(user['org_id'],user['id']))}&ids
    while True:
        expanded=roots|{r['id'] for r in rows if r['parent_id'] in roots}
        if expanded==roots: return roots
        roots=expanded
class Assignment(BaseModel):
    unit_ids:list[str]=Field(max_length=200)
@router.put('/users/{uid}/scopes')
def assign(uid:str,data:Assignment,user=Depends(require('org_admin'))):
    with connect() as c:
        ensure(c); org=user['org_id']; row=c.execute('SELECT role FROM users WHERE org_id=? AND id=?',(org,uid)).fetchone()
        if not row or row['role'] not in SCOPED: raise HTTPException(404,'Scoped account not found.')
        if not set(data.unit_ids)<=allowed(c,user): raise HTTPException(400,'Invalid organisation unit.')
        c.execute('DELETE FROM user_scopes WHERE org_id=? AND user_id=?',(org,uid))
        c.executemany('INSERT INTO user_scopes VALUES(?,?,?)',[(org,uid,i) for i in set(data.unit_ids)])
        audit(c,user,'assign','user_scope',uid,data.model_dump())
    return data.model_dump()
@router.get('/scoped-workspace')
def workspace(user=Depends(current_user)):
    with connect() as c:
        ids=allowed(c,user); org=user['org_id']; out={}
        for table,key in [('org_units','id'),('targets','unit_id'),('issues','unit_id')]:
            out[table]=[dict(r) for r in c.execute(f'SELECT * FROM {table} WHERE org_id=?',(org,)) if r[key] in ids]
        return out

# Dedicated routes: never grant scoped users access to organisation-wide handlers.
from .security import TargetIn, IssueIn, IssueUpdate, V5CalculateIn, now
import secrets, json

def check_unit(c,user,unit):
    if not unit or unit not in allowed(c,user):
        raise HTTPException(404,'Assigned unit not found.')

@router.post('/scoped-workspace/targets')
def scoped_target(data:TargetIn,user=Depends(require(*SCOPED))):
    with connect() as c:
        c.execute('BEGIN IMMEDIATE'); check_unit(c,user,data.unit_id)
        tid=secrets.token_hex(16)
        c.execute('INSERT INTO targets VALUES(?,?,?,?,?,?,?,?,?)',(tid,user['org_id'],data.unit_id,data.programme,data.indicator,data.year,data.target,data.unit,now()))
        audit(c,user,'create','target',tid,data.model_dump())
    return {'id':tid}

@router.post('/scoped-workspace/issues')
def scoped_issue(data:IssueIn,user=Depends(require(*SCOPED))):
    with connect() as c:
        c.execute('BEGIN IMMEDIATE'); check_unit(c,user,data.unit_id)
        iid=secrets.token_hex(16); t=now()
        c.execute('INSERT INTO issues VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(iid,user['org_id'],data.unit_id,data.title,data.description,data.category,data.severity,'open',data.owner,data.due_date,user['id'],t,t))
        audit(c,user,'create','issue',iid,data.model_dump())
    return {'id':iid}

@router.patch('/scoped-workspace/issues/{iid}')
def scoped_issue_update(iid:str,data:IssueUpdate,user=Depends(require(*SCOPED))):
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT unit_id FROM issues WHERE id=? AND org_id=?',(iid,user['org_id'])).fetchone()
        check_unit(c,user,row[0] if row else None)
        c.execute('UPDATE issues SET status=?,owner=?,updated_at=? WHERE id=? AND org_id=?',(data.status,data.owner,now(),iid,user['org_id']))
        audit(c,user,'update','issue',iid,data.model_dump())
    return {'id':iid}

class ScopedCalculation(V5CalculateIn):
    unit_id:str

@router.post('/scoped-workspace/scenarios')
def scoped_calculate(data:ScopedCalculation,user=Depends(require(*SCOPED))):
    from main import resolve_v5_profiles
    from impact_v4.engine import Setup,MethodInput,run_model
    with connect() as c:
        c.execute('BEGIN IMMEDIATE'); check_unit(c,user,data.unit_id)
        if data.end_year<data.start_year: raise HTTPException(422,'Invalid reporting years.')
        try:
            payload,snapshots=resolve_v5_profiles(data.model_dump(exclude={'unit_id'}),user)
            methods=[MethodInput(**{**m,'services':{int(k):v for k,v in m['services'].items()}}) for m in payload['methods']]
            result=run_model(Setup(**payload['setup']),methods,data.start_year,data.end_year)
            result['secondary_data_profiles']=snapshots; payload['secondary_data_profiles']=snapshots
            encoded=json.dumps(result,allow_nan=False)
        except (ValueError,TypeError,KeyError) as e: raise HTTPException(422,str(e))
        pid=secrets.token_hex(16)
        c.execute('CREATE TABLE IF NOT EXISTS scoped_scenarios(org_id TEXT,project_id TEXT PRIMARY KEY,unit_id TEXT NOT NULL)')
        c.execute('INSERT INTO v5_projects VALUES(?,?,?,?,?,?,?)',(pid,user['org_id'],data.project_name,data.country,now(),json.dumps(payload,allow_nan=False),encoded))
        c.execute('INSERT INTO scoped_scenarios VALUES(?,?,?)',(user['org_id'],pid,data.unit_id))
        audit(c,user,'calculate','scenario',pid,{'unit_id':data.unit_id})
    return {'id':pid,'result':result}

@router.get('/scoped-workspace/scenarios')
def scoped_scenarios(user=Depends(require(*SCOPED))):
    with connect() as c:
        ids=allowed(c,user)
        c.execute('CREATE TABLE IF NOT EXISTS scoped_scenarios(org_id TEXT,project_id TEXT PRIMARY KEY,unit_id TEXT NOT NULL)')
        return [dict(r) for r in c.execute('SELECT p.id,p.name,p.country,p.created_at,s.unit_id FROM v5_projects p JOIN scoped_scenarios s ON s.project_id=p.id AND s.org_id=p.org_id WHERE p.org_id=?',(user['org_id'],)) if r['unit_id'] in ids]

@router.get('/scoped-workspace/scenarios/{pid}')
def scoped_scenario(pid:str,user=Depends(require(*SCOPED))):
    with connect() as c:
        c.execute('CREATE TABLE IF NOT EXISTS scoped_scenarios(org_id TEXT,project_id TEXT PRIMARY KEY,unit_id TEXT NOT NULL)')
        r=c.execute('SELECT p.payload,p.results,s.unit_id FROM v5_projects p JOIN scoped_scenarios s ON s.project_id=p.id AND s.org_id=p.org_id WHERE p.org_id=? AND p.id=?',(user['org_id'],pid)).fetchone()
        check_unit(c,user,r['unit_id'] if r else None)
        return {'input':json.loads(r['payload']),'result':json.loads(r['results'])}

class ReviewAction(BaseModel):
    action:str=Field(pattern='^(submit|return|approve)$')
    note:str=Field(default='',max_length=2000)

def ensure_reviews(c):
    c.execute('CREATE TABLE IF NOT EXISTS scenario_reviews(org_id TEXT NOT NULL,project_id TEXT PRIMARY KEY,status TEXT NOT NULL,submitted_by TEXT,reviewed_by TEXT,note TEXT NOT NULL DEFAULT "")')

@router.get('/scoped-workspace/reviews')
def reviews(user=Depends(current_user)):
    with connect() as c:
        ensure_reviews(c)
        c.execute('CREATE TABLE IF NOT EXISTS scoped_scenarios(org_id TEXT,project_id TEXT PRIMARY KEY,unit_id TEXT NOT NULL)')
        ids=allowed(c,user)
        return [dict(r) for r in c.execute('SELECT p.id,p.name,s.unit_id,COALESCE(r.status,\'draft\') status,r.note FROM v5_projects p JOIN scoped_scenarios s ON s.project_id=p.id AND s.org_id=p.org_id LEFT JOIN scenario_reviews r ON r.project_id=p.id AND r.org_id=p.org_id WHERE p.org_id=?',(user['org_id'],)) if r['unit_id'] in ids]

@router.post('/scoped-workspace/reviews/{pid}')
def review(pid:str,data:ReviewAction,user=Depends(require(*SCOPED,'org_admin','approver'))):
    with connect() as c:
        c.execute('BEGIN IMMEDIATE'); ensure_reviews(c)
        c.execute('CREATE TABLE IF NOT EXISTS scoped_scenarios(org_id TEXT,project_id TEXT PRIMARY KEY,unit_id TEXT NOT NULL)')
        org=user['org_id']; row=c.execute('SELECT unit_id FROM scoped_scenarios WHERE org_id=? AND project_id=?',(org,pid)).fetchone()
        check_unit(c,user,row[0] if row else None)
        r=c.execute('SELECT * FROM scenario_reviews WHERE org_id=? AND project_id=?',(org,pid)).fetchone()
        status=r['status'] if r else 'draft'
        if data.action=='submit' and user['role'] in SCOPED and status in ('draft','returned'):
            c.execute('INSERT OR REPLACE INTO scenario_reviews VALUES(?,?,?,?,?,?)',(org,pid,'submitted',user['id'],None,data.note)); status='submitted'
        elif data.action in ('return','approve') and user['role'] in ('org_admin','approver','platform_admin') and status=='submitted' and r['submitted_by']!=user['id']:
            status='approved' if data.action=='approve' else 'returned'
            c.execute('UPDATE scenario_reviews SET status=?,reviewed_by=?,note=? WHERE org_id=? AND project_id=?',(status,user['id'],data.note,org,pid))
        else: raise HTTPException(409,'Transition not permitted for this role or status.')
        audit(c,user,data.action,'scenario_review',pid,data.model_dump())
    return {'status':status}
