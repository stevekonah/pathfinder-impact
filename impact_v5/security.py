from __future__ import annotations
import os, sqlite3, hashlib, secrets, hmac, json
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from impact_v4.engine import Setup, MethodInput, run_model

router = APIRouter(prefix="/api/v5", tags=["V5 organisation and portfolio"])
DB_PATH = os.environ.get("IMPACT_V5_DB", os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "impact_v5.sqlite3"))
ROLES = {"platform_admin", "org_admin", "regional_admin", "country_manager", "programme_manager", "mel_officer", "finance_officer", "approver", "executive_viewer"}
WRITE_ROLES = {"platform_admin", "org_admin", "regional_admin", "country_manager", "programme_manager", "mel_officer", "finance_officer", "approver"}

def connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c=sqlite3.connect(DB_PATH); c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.execute("PRAGMA busy_timeout=5000")
    return c

def init_db():
    c=connect()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS organisations(id TEXT PRIMARY KEY,name TEXT NOT NULL,slug TEXT UNIQUE NOT NULL,currency TEXT NOT NULL DEFAULT 'USD',created_at TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,org_id TEXT NOT NULL,email TEXT NOT NULL,password_hash TEXT NOT NULL,role TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL,UNIQUE(org_id,email),FOREIGN KEY(org_id) REFERENCES organisations(id));
    CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,user_id TEXT NOT NULL,expires_at TEXT NOT NULL,created_at TEXT NOT NULL,FOREIGN KEY(user_id) REFERENCES users(id));
    CREATE TABLE IF NOT EXISTS org_units(id TEXT PRIMARY KEY,org_id TEXT NOT NULL,parent_id TEXT,name TEXT NOT NULL,unit_type TEXT NOT NULL,code TEXT,active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL,FOREIGN KEY(org_id) REFERENCES organisations(id),FOREIGN KEY(parent_id) REFERENCES org_units(id));
    CREATE TABLE IF NOT EXISTS targets(id TEXT PRIMARY KEY,org_id TEXT NOT NULL,unit_id TEXT,programme TEXT NOT NULL,indicator TEXT NOT NULL,year INTEGER NOT NULL,target REAL NOT NULL,unit TEXT NOT NULL,created_at TEXT NOT NULL,FOREIGN KEY(org_id) REFERENCES organisations(id),FOREIGN KEY(unit_id) REFERENCES org_units(id));
    CREATE TABLE IF NOT EXISTS finance(id TEXT PRIMARY KEY,org_id TEXT NOT NULL,unit_id TEXT,programme TEXT NOT NULL,year INTEGER NOT NULL,budget REAL NOT NULL DEFAULT 0,actual REAL NOT NULL DEFAULT 0,commitments REAL NOT NULL DEFAULT 0,currency TEXT NOT NULL,created_at TEXT NOT NULL,FOREIGN KEY(org_id) REFERENCES organisations(id),FOREIGN KEY(unit_id) REFERENCES org_units(id));
    CREATE TABLE IF NOT EXISTS issues(id TEXT PRIMARY KEY,org_id TEXT NOT NULL,unit_id TEXT,title TEXT NOT NULL,description TEXT NOT NULL,category TEXT NOT NULL,severity TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'open',owner TEXT,due_date TEXT,created_by TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,FOREIGN KEY(org_id) REFERENCES organisations(id),FOREIGN KEY(unit_id) REFERENCES org_units(id));
    CREATE TABLE IF NOT EXISTS audit(id TEXT PRIMARY KEY,org_id TEXT NOT NULL,user_id TEXT,action TEXT NOT NULL,entity TEXT NOT NULL,entity_id TEXT,details TEXT NOT NULL,created_at TEXT NOT NULL,FOREIGN KEY(org_id) REFERENCES organisations(id));
    CREATE TABLE IF NOT EXISTS v5_projects(id TEXT PRIMARY KEY,org_id TEXT NOT NULL,name TEXT NOT NULL,country TEXT,created_at TEXT NOT NULL,payload TEXT NOT NULL,results TEXT NOT NULL,FOREIGN KEY(org_id) REFERENCES organisations(id));
    CREATE INDEX IF NOT EXISTS ix_v5_projects_org ON v5_projects(org_id,created_at);
    CREATE INDEX IF NOT EXISTS ix_users_org ON users(org_id);
    CREATE INDEX IF NOT EXISTS ix_units_org ON org_units(org_id);
    CREATE INDEX IF NOT EXISTS ix_targets_org_year ON targets(org_id,year);
    CREATE INDEX IF NOT EXISTS ix_finance_org_year ON finance(org_id,year);
    CREATE INDEX IF NOT EXISTS ix_issues_org_status ON issues(org_id,status);
    """)
    c.commit(); c.close()

def now(): return datetime.now(timezone.utc).isoformat()
def pw_hash(password:str)->str:
    if len(password)>1024: raise HTTPException(400,"Password too long.")
    if len(password)<12: raise HTTPException(400,"Password must be at least 12 characters.")
    salt=secrets.token_bytes(16)
    digest=hashlib.pbkdf2_hmac("sha256",password.encode(),salt,310000)
    return "pbkdf2_sha256$310000$"+salt.hex()+"$"+digest.hex()
def pw_verify(password, encoded):
    try:
        _, rounds, salt, digest=encoded.split("$")
        check=hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),int(rounds)).hex()
        return hmac.compare_digest(check,digest)
    except Exception: return False

class Bootstrap(BaseModel):
    bootstrap_key:str
    organisation_name:str=Field(min_length=2,max_length=160)
    slug:str=Field(min_length=2,max_length=60,pattern=r"^[a-z0-9][a-z0-9-]+$")
    currency:str=Field(default="USD",min_length=3,max_length=3)
    admin_email:str
    admin_password:str=Field(min_length=12)
class Login(BaseModel):
    organisation_slug:str
    email:str
    password:str=Field(max_length=1024)
class V5CalculateIn(BaseModel):
    project_name:str=Field(default="Untitled project",max_length=180)
    country:str=Field(default="",max_length=120)
    start_year:int=Field(ge=1900,le=2200)
    end_year:int=Field(ge=1900,le=2200)
    setup:dict
    methods:list[dict]

class UserCreate(BaseModel):
    email:str
    password:str=Field(min_length=12)
    role:str
class UserStatus(BaseModel):
    active:bool

class OrganisationUpdate(BaseModel):
    name:str=Field(min_length=2,max_length=160)
    currency:str=Field(min_length=3,max_length=3)

class UnitIn(BaseModel):
    name:str=Field(min_length=1,max_length=120)
    unit_type:str=Field(pattern=r"^(global|region|country|programme|project)$")
    parent_id:Optional[str]=None
    code:Optional[str]=None
class TargetIn(BaseModel):
    unit_id:Optional[str]=None
    programme:str
    indicator:str
    year:int=Field(ge=1900,le=2200)
    target:float=Field(ge=0)
    unit:str
class FinanceIn(BaseModel):
    unit_id:Optional[str]=None
    programme:str
    year:int=Field(ge=1900,le=2200)
    budget:float=Field(ge=0)
    actual:float=Field(ge=0)
    commitments:float=Field(ge=0)
    currency:str=Field(min_length=3,max_length=3)
class IssueIn(BaseModel):
    unit_id:Optional[str]=None
    title:str=Field(min_length=3,max_length=180)
    description:str=Field(min_length=1,max_length=5000)
    category:str=Field(default="data_quality",max_length=80)
    severity:str=Field(pattern=r"^(low|medium|high|critical)$")
    owner:Optional[str]=None
    due_date:Optional[str]=None
class IssueUpdate(BaseModel):
    status:str=Field(pattern=r"^(open|in_progress|blocked|resolved|closed)$")
    owner:Optional[str]=None

def current_user(authorization:Optional[str]=Header(default=None)):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401,"Bearer access token required.")
    token=authorization[7:].strip()
    if not token: raise HTTPException(401,"Bearer access token required.")
    c=connect()
    row=c.execute("""SELECT u.id,u.org_id,u.email,u.role,o.name AS organisation,o.slug,o.currency
        FROM sessions s JOIN users u ON u.id=s.user_id JOIN organisations o ON o.id=u.org_id
        WHERE s.token_hash=? AND s.expires_at>? AND u.active=1 AND o.active=1""",
        (hashlib.sha256(token.encode()).hexdigest(),now())).fetchone()
    c.close()
    if not row: raise HTTPException(401,"Session is invalid or expired. Please sign in again.")
    return dict(row)

def require(*roles):
    def dep(user=Depends(current_user)):
        if user["role"] not in roles and user["role"]!="platform_admin":
            raise HTTPException(403,"Your role is not authorised for this action.")
        return user
    return dep

def audit(c,user,action,entity,entity_id,details=None):
    c.execute("INSERT INTO audit VALUES(?,?,?,?,?,?,?,?)",(secrets.token_hex(16),user["org_id"],user["id"],action,entity,entity_id,json.dumps(details or {}),now()))

@router.post("/bootstrap")
def bootstrap(data:Bootstrap):
    expected=os.environ.get("IMPACT_V5_BOOTSTRAP_KEY")
    if not expected: raise HTTPException(503,"Bootstrap is disabled. Set IMPACT_V5_BOOTSTRAP_KEY securely before initial setup.")
    if not hmac.compare_digest(data.bootstrap_key,expected): raise HTTPException(403,"Invalid bootstrap key.")
    c=connect()
    try:
        oid=secrets.token_hex(16); uid=secrets.token_hex(16)
        c.execute("INSERT INTO organisations(id,name,slug,currency,created_at) VALUES(?,?,?,?,?)",(oid,data.organisation_name,data.slug,data.currency.upper(),now()))
        c.execute("INSERT INTO users(id,org_id,email,password_hash,role,created_at) VALUES(?,?,?,?,?,?)",(uid,oid,data.admin_email.lower(),pw_hash(data.admin_password),"org_admin",now()))
        c.commit()
        return {"organisation_id":oid,"organisation":data.organisation_name,"admin_user_id":uid,"status":"created"}
    except sqlite3.IntegrityError: raise HTTPException(409,"Organisation slug or admin email already exists.")
    finally: c.close()

@router.post("/auth/login")
def login(data:Login):
    c=connect()
    row=c.execute("SELECT u.* FROM users u JOIN organisations o ON o.id=u.org_id WHERE o.slug=? AND lower(u.email)=? AND u.active=1 AND o.active=1",(data.organisation_slug,data.email.lower())).fetchone()
    if not row or not pw_verify(data.password,row["password_hash"]):
        c.close(); raise HTTPException(401,"Invalid organisation, email or password.")
    c.execute("DELETE FROM sessions WHERE expires_at<=?",(now(),))
    token=secrets.token_urlsafe(40); exp=(datetime.now(timezone.utc)+timedelta(hours=8)).isoformat()
    c.execute("INSERT INTO sessions VALUES(?,?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),row["id"],exp,now()))
    c.commit(); c.close()
    return {"access_token":token,"token_type":"bearer","expires_at":exp,"role":row["role"],"organisation_id":row["org_id"]}

@router.post("/auth/logout")
def logout(user=Depends(current_user),authorization:Optional[str]=Header(default=None)):
    token=authorization[7:].strip()
    if not token: raise HTTPException(401,"Bearer access token required.")
    c=connect(); c.execute("DELETE FROM sessions WHERE token_hash=?",(hashlib.sha256(token.encode()).hexdigest(),)); c.commit(); c.close()
    return {"status":"signed_out"}

@router.get("/me")
def me(user=Depends(current_user)):
    return {k:v for k,v in user.items() if k not in {"id"}}

@router.get("/organisation")
def organisation_profile(user=Depends(current_user)):
    return {"name":user["organisation"],"slug":user["slug"],"currency":user["currency"],"id":user["org_id"]}

@router.patch("/organisation")
def update_organisation(data:OrganisationUpdate,user=Depends(require("org_admin"))):
    c=connect()
    c.execute("UPDATE organisations SET name=?,currency=? WHERE id=?",(data.name,data.currency.upper(),user["org_id"]))
    audit(c,user,"update","organisation",user["org_id"],data.model_dump()); c.commit(); c.close()
    return {"name":data.name,"currency":data.currency.upper()}

@router.get("/users")
def list_users(user=Depends(require("org_admin"))):
    c=connect(); rows=c.execute("SELECT id,email,role,active,created_at FROM users WHERE org_id=? ORDER BY email",(user["org_id"],)).fetchall(); c.close()
    return [dict(r) for r in rows]

@router.post("/users")
def create_user(data:UserCreate,user=Depends(require("org_admin"))):
    if data.role not in ROLES - {"platform_admin"}: raise HTTPException(400,"Unsupported organisation role.")
    c=connect(); uid=secrets.token_hex(16)
    try:
        c.execute("INSERT INTO users(id,org_id,email,password_hash,role,created_at) VALUES(?,?,?,?,?,?)",
                  (uid,user["org_id"],data.email.lower(),pw_hash(data.password),data.role,now()))
        audit(c,user,"create","user",uid,{"email":data.email.lower(),"role":data.role}); c.commit()
    except sqlite3.IntegrityError:
        c.close(); raise HTTPException(409,"A user with this email already exists in the organisation.")
    c.close(); return {"id":uid,"email":data.email.lower(),"role":data.role,"active":True}

@router.patch("/users/{user_id}")
def set_user_status(user_id:str,data:UserStatus,user=Depends(require("org_admin"))):
    c=connect()
    row=c.execute("SELECT id FROM users WHERE id=? AND org_id=?",(user_id,user["org_id"])).fetchone()
    if not row: c.close(); raise HTTPException(404,"User not found in this organisation.")
    if user_id==user["id"] and not data.active: c.close(); raise HTTPException(400,"You cannot deactivate your own account.")
    c.execute("UPDATE users SET active=? WHERE id=? AND org_id=?",(int(data.active),user_id,user["org_id"]))
    if not data.active: c.execute("DELETE FROM sessions WHERE user_id=?",(user_id,))
    audit(c,user,"update","user",user_id,{"active":data.active}); c.commit(); c.close()
    return {"id":user_id,"active":data.active}

@router.post("/units")
def create_unit(data:UnitIn,user=Depends(require("org_admin","regional_admin","country_manager"))):
    c=connect()
    if data.parent_id:
        parent=c.execute("SELECT id,unit_type FROM org_units WHERE id=? AND org_id=? AND active=1",(data.parent_id,user["org_id"])).fetchone()
        if not parent: c.close(); raise HTTPException(400,"Parent unit is not in this organisation.")
        order={"global":0,"region":1,"country":2,"programme":3,"project":4}
        if order[data.unit_type] != order[parent["unit_type"]]+1 and not (parent["unit_type"]=="global" and data.unit_type=="country"):
            c.close(); raise HTTPException(400,"Hierarchy must follow global > region > country > programme > project.")
    elif data.unit_type not in ("global","region","country"):
        c.close(); raise HTTPException(400,"A root unit must have type global.")
    uid=secrets.token_hex(16)
    c.execute("INSERT INTO org_units(id,org_id,parent_id,name,unit_type,code,created_at) VALUES(?,?,?,?,?,?,?)",(uid,user["org_id"],data.parent_id,data.name,data.unit_type,data.code,now()))
    audit(c,user,"create","org_unit",uid,data.model_dump()); c.commit(); c.close()
    return {"id":uid,**data.model_dump(),"organisation_id":user["org_id"]}

@router.get("/units")
def list_units(user=Depends(current_user)):
    c=connect(); rows=c.execute("SELECT id,parent_id,name,unit_type,code,active FROM org_units WHERE org_id=? ORDER BY unit_type,name",(user["org_id"],)).fetchall(); c.close()
    return [dict(r) for r in rows]

@router.post("/targets")
def create_target(data:TargetIn,user=Depends(require(*WRITE_ROLES))):
    c=connect()
    if data.unit_id and not c.execute("SELECT 1 FROM org_units WHERE id=? AND org_id=?",(data.unit_id,user["org_id"])).fetchone():
        c.close(); raise HTTPException(400,"Organisational unit not found in this organisation.")
    tid=secrets.token_hex(16)
    c.execute("INSERT INTO targets VALUES(?,?,?,?,?,?,?,?,?)",(tid,user["org_id"],data.unit_id,data.programme,data.indicator,data.year,data.target,data.unit,now()))
    audit(c,user,"create","target",tid,data.model_dump()); c.commit(); c.close()
    return {"id":tid,**data.model_dump()}

@router.get("/targets")
def list_targets(year:Optional[int]=None,user=Depends(current_user)):
    c=connect(); q="SELECT id,unit_id,programme,indicator,year,target,unit FROM targets WHERE org_id=?"; args=[user["org_id"]]
    if year is not None: q+=" AND year=?"; args.append(year)
    rows=c.execute(q+" ORDER BY year,programme,indicator",args).fetchall(); c.close()
    return [dict(r) for r in rows]

@router.post("/finance")
def create_finance(data:FinanceIn,user=Depends(require("org_admin","finance_officer"))):
    c=connect()
    if data.unit_id and not c.execute("SELECT 1 FROM org_units WHERE id=? AND org_id=?",(data.unit_id,user["org_id"])).fetchone():
        c.close(); raise HTTPException(400,"Organisational unit not found in this organisation.")
    if data.actual+data.commitments>data.budget and data.budget>0: # allowed, but flagged in dashboard
        pass
    fid=secrets.token_hex(16)
    c.execute("INSERT INTO finance VALUES(?,?,?,?,?,?,?,?,?,?)",(fid,user["org_id"],data.unit_id,data.programme,data.year,data.budget,data.actual,data.commitments,data.currency.upper(),now()))
    audit(c,user,"create","finance",fid,data.model_dump()); c.commit(); c.close()
    return {"id":fid,**data.model_dump()}

@router.get("/finance")
def list_finance(year:Optional[int]=None,user=Depends(require("org_admin","finance_officer","executive_viewer","regional_admin","country_manager"))):
    c=connect(); q="SELECT id,unit_id,programme,year,budget,actual,commitments,currency FROM finance WHERE org_id=?"; args=[user["org_id"]]
    if year is not None: q+=" AND year=?"; args.append(year)
    rows=c.execute(q+" ORDER BY year,programme",args).fetchall(); c.close()
    return [dict(r) for r in rows]

@router.post("/issues")
def create_issue(data:IssueIn,user=Depends(require(*WRITE_ROLES))):
    c=connect()
    if data.unit_id and not c.execute("SELECT 1 FROM org_units WHERE id=? AND org_id=?",(data.unit_id,user["org_id"])).fetchone():
        c.close(); raise HTTPException(400,"Organisational unit not found in this organisation.")
    iid=secrets.token_hex(16); t=now()
    c.execute("INSERT INTO issues VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",(iid,user["org_id"],data.unit_id,data.title,data.description,data.category,data.severity,"open",data.owner,data.due_date,user["id"],t,t))
    audit(c,user,"create","issue",iid,data.model_dump()); c.commit(); c.close()
    return {"id":iid,"status":"open",**data.model_dump()}

@router.get("/issues")
def list_issues(status:Optional[str]=None,user=Depends(current_user)):
    c=connect(); q="SELECT id,unit_id,title,description,category,severity,status,owner,due_date,created_at,updated_at FROM issues WHERE org_id=?"; args=[user["org_id"]]
    if status: q+=" AND status=?"; args.append(status)
    rows=c.execute(q+" ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,created_at DESC",args).fetchall(); c.close()
    return [dict(r) for r in rows]

@router.patch("/issues/{issue_id}")
def update_issue(issue_id:str,data:IssueUpdate,user=Depends(require(*WRITE_ROLES))):
    c=connect(); row=c.execute("SELECT id FROM issues WHERE id=? AND org_id=?",(issue_id,user["org_id"])).fetchone()
    if not row: c.close(); raise HTTPException(404,"Issue not found.")
    c.execute("UPDATE issues SET status=?,owner=?,updated_at=? WHERE id=? AND org_id=?",(data.status,data.owner,now(),issue_id,user["org_id"]))
    audit(c,user,"update","issue",issue_id,data.model_dump()); c.commit(); c.close()
    return {"id":issue_id,**data.model_dump()}

@router.post("/calculate")
def calculate_v5(data:V5CalculateIn,user=Depends(require(*WRITE_ROLES))):
    if data.end_year < data.start_year: raise HTTPException(422,"end_year must be greater than or equal to start_year.")
    try:
        from main import resolve_v5_profiles
        resolved, snapshots = resolve_v5_profiles(data.model_dump(), user)
        setup=Setup(**resolved["setup"])
        methods=[]
        for raw in resolved["methods"]:
            item=dict(raw)
            item["services"]={int(k):v for k,v in (item.get("services") or {}).items()}
            methods.append(MethodInput(**item))
        result=run_model(setup,methods,data.start_year,data.end_year)
    except Exception as exc:
        raise HTTPException(422,detail=str(exc))
    pid=secrets.token_hex(16); created=now(); payload=resolved; payload["secondary_data_profiles"]=snapshots
    result["secondary_data_profiles"]=snapshots
    c=connect()
    c.execute("INSERT INTO v5_projects VALUES(?,?,?,?,?,?,?)",(pid,user["org_id"],data.project_name,data.country,created,json.dumps(payload),json.dumps(result)))
    audit(c,user,"calculate","scenario",pid,{"country":data.country,"start_year":data.start_year,"end_year":data.end_year})
    c.commit(); c.close()
    result["project"]={"id":pid,"name":data.project_name,"country":data.country,"created_at":created}
    return result

@router.get("/projects")
def list_v5_projects(user=Depends(current_user)):
    c=connect(); rows=c.execute("SELECT id,name,country,created_at FROM v5_projects WHERE org_id=? ORDER BY created_at DESC",(user["org_id"],)).fetchall(); c.close()
    return [dict(r) for r in rows]

@router.get("/projects/{project_id}")
def get_v5_project(project_id:str,user=Depends(current_user)):
    c=connect(); row=c.execute("SELECT id,name,country,created_at,payload,results FROM v5_projects WHERE id=? AND org_id=?",(project_id,user["org_id"])).fetchone(); c.close()
    if not row: raise HTTPException(404,"Scenario not found.")
    return {"project":{"id":row["id"],"name":row["name"],"country":row["country"],"created_at":row["created_at"]},
        "input":json.loads(row["payload"]),"result":json.loads(row["results"])}

@router.get("/dashboard")
def dashboard(year:Optional[int]=None,user=Depends(current_user)):
    c=connect(); org=user["org_id"]
    tq="SELECT COUNT(*),COALESCE(SUM(target),0) FROM targets WHERE org_id=?"; ta=[org]
    fq="SELECT COUNT(*),COALESCE(SUM(budget),0),COALESCE(SUM(actual),0),COALESCE(SUM(commitments),0) FROM finance WHERE org_id=?"; fa=[org]
    iq="SELECT COUNT(*),SUM(CASE WHEN status NOT IN ('resolved','closed') THEN 1 ELSE 0 END),SUM(CASE WHEN severity='critical' AND status NOT IN ('resolved','closed') THEN 1 ELSE 0 END) FROM issues WHERE org_id=?"
    if year is not None:
        tq+=" AND year=?"; ta.append(year); fq+=" AND year=?"; fa.append(year)
    t=c.execute(tq,ta).fetchone(); f=c.execute(fq,fa).fetchone(); i=c.execute(iq,[org]).fetchone()
    unit_count=c.execute("SELECT COUNT(*) FROM org_units WHERE org_id=? AND active=1",(org,)).fetchone()[0]
    scenario_count=c.execute("SELECT COUNT(*) FROM v5_projects WHERE org_id=?",(org,)).fetchone()[0]
    groups=[dict(r) for r in c.execute("SELECT currency,SUM(budget) budget,SUM(actual) actual,SUM(commitments) commitments FROM finance WHERE org_id=?"+(" AND year=?" if year is not None else "")+" GROUP BY currency",fa)]
    allowed=user['role'] in ('org_admin','platform_admin','finance_officer','executive_viewer','regional_admin','country_manager')
    if not allowed: groups=[]
    c.close()
    return {"organisation":user["organisation"],"year":year,"organisation_units":unit_count,"calculation_scenarios":scenario_count,
        "targets":{"indicator_targets":t[0],"target_sum":t[1]},
        "finance":{"records":f[0] if allowed else None,"budget":f[1] if allowed and len(groups)<=1 else None,"actual":f[2] if allowed and len(groups)<=1 else None,"commitments":f[3] if allowed and len(groups)<=1 else None,"by_currency":groups,
                   "utilisation_rate":(f[2]/f[1] if allowed and len(groups)==1 and f[1] else None),"over_budget":bool(f[1] and f[2]+f[3]>f[1]) if allowed and len(groups)==1 else None},
        "issues":{"total":i[0] or 0,"open":i[1] or 0,"critical_open":i[2] or 0}}

@router.get("/hierarchy")
def hierarchy(user=Depends(current_user)):
    c=connect()
    rows=c.execute("SELECT id,parent_id,name,unit_type,code,active FROM org_units WHERE org_id=? AND active=1 ORDER BY name",(user["org_id"],)).fetchall()
    c.close()
    nodes={r["id"]:{**dict(r),"children":[]} for r in rows}
    roots=[]
    for node in nodes.values():
        if node["parent_id"] in nodes: nodes[node["parent_id"]]["children"].append(node)
        else: roots.append(node)
    return roots

@router.get("/portfolio")
def portfolio(year:Optional[int]=None,user=Depends(current_user)):
    c=connect(); org=user["org_id"]
    units=c.execute("SELECT id,parent_id,name,unit_type,code FROM org_units WHERE org_id=? AND active=1 ORDER BY unit_type,name",(org,)).fetchall()
    unit_rows=[]
    for u in units:
        uid=u["id"]
        tq="SELECT COUNT(*),COALESCE(SUM(target),0) FROM targets WHERE org_id=? AND unit_id=?"
        fq="SELECT COUNT(*),COALESCE(SUM(budget),0),COALESCE(SUM(actual),0),COALESCE(SUM(commitments),0) FROM finance WHERE org_id=? AND unit_id=?"
        iq="SELECT COUNT(*) FROM issues WHERE org_id=? AND unit_id=? AND status NOT IN ('resolved','closed')"
        args=[org,uid]
        if year is not None:
            tq+=" AND year=?"; fq+=" AND year=?"; args.append(year)
        t=c.execute(tq,args).fetchone(); f=c.execute(fq,args).fetchone(); i=c.execute(iq,[org,uid]).fetchone()
        unit_rows.append({"id":uid,"parent_id":u["parent_id"],"name":u["name"],"unit_type":u["unit_type"],"code":u["code"],
            "target_records":t[0],"target_sum":t[1],"budget":f[1],"actual":f[2],"commitments":f[3],
            "utilisation_rate":(f[2]/f[1] if f[1] else None),"open_issues":i[0]})
    pq="SELECT programme,COUNT(*),COALESCE(SUM(budget),0),COALESCE(SUM(actual),0),COALESCE(SUM(commitments),0) FROM finance WHERE org_id=?"
    pa=[org]
    if year is not None: pq+=" AND year=?"; pa.append(year)
    pq+=" GROUP BY programme ORDER BY programme"
    programmes=[{"programme":r[0],"financial_records":r[1],"budget":r[2],"actual":r[3],"commitments":r[4]} for r in c.execute(pq,pa).fetchall()]
    scenario_rows=c.execute("SELECT id,name,country,payload,results FROM v5_projects WHERE org_id=? ORDER BY created_at DESC",(org,)).fetchall()
    scenario_summary=[]
    for row in scenario_rows:
        payload=json.loads(row["payload"]); result=json.loads(row["results"])
        if year is not None and not (payload.get("start_year",year)<=year<=payload.get("end_year",year)): continue
        annual=[a for y,a in (result.get("annual") or {}).items() if year is None or int(y)==year]
        scenario_summary.append({"id":row["id"],"name":row["name"],"country":row["country"],
            "pregnancies_averted":sum(a["pregnancies_averted"] for a in annual) if annual and all("pregnancies_averted" in a for a in annual) else None,
            "births_averted":sum(a["births_averted"] for a in annual) if annual and all("births_averted" in a for a in annual) else None,
            "maternal_deaths_averted":sum(a["maternal_deaths_averted"] for a in annual) if annual and all("maternal_deaths_averted" in a for a in annual) else None})
    c.close()
    scenario_totals={k:sum(x[k] for x in scenario_summary) if scenario_summary and all(x[k] is not None for x in scenario_summary) else None for k in ("pregnancies_averted","births_averted","maternal_deaths_averted")}
    return {"organisation":user["organisation"],"year":year,"unit_count":len(unit_rows),"units":unit_rows,"programmes":programmes,
        "calculation_scenarios":scenario_summary,"scenario_count":len(scenario_summary),"scenario_totals":scenario_totals,
        "note":"Breakdowns use the organisation-configured hierarchy and only records assigned to each unit. Organisation-wide records without a unit_id remain in the organisation dashboard totals, not in unit-level breakdowns. Scenario totals sum saved scenario snapshots; alternative or overlapping scenarios must not be summed as unique programme impact."}

@router.get("/portfolio/export")
def export_portfolio(year:Optional[int]=None,user=Depends(current_user)):
    data=portfolio(year,user)
    from io import BytesIO
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb=Workbook(); ws=wb.active; ws.title="Organisation Units"
    ws.append(["Unit","Type","Code","Target records","Target sum","Budget","Actual","Commitments","Utilisation rate","Open issues"])
    for r in data["units"]:
        ws.append([r["name"],r["unit_type"],r["code"],r["target_records"],r["target_sum"],r["budget"],r["actual"],r["commitments"],r["utilisation_rate"],r["open_issues"]])
    ps=wb.create_sheet("Programme Financials")
    ps.append(["Programme","Financial records","Budget","Actual","Commitments"])
    for r in data["programmes"]: ps.append([r["programme"],r["financial_records"],r["budget"],r["actual"],r["commitments"]])
    cs=wb.create_sheet("Impact Scenarios")
    cs.append(["Scenario","Country","Pregnancies averted","Births averted","Maternal deaths averted"])
    for r in data["calculation_scenarios"]:
        cs.append([r["name"],r["country"],r["pregnancies_averted"],r["births_averted"],r["maternal_deaths_averted"]])
    for sh in wb.worksheets:
        sh.freeze_panes="A2"; sh.auto_filter.ref=sh.dimensions
        for cell in sh[1]:
            cell.font=Font(bold=True,color="FFFFFF"); cell.fill=PatternFill("solid",fgColor="17365D")
        for idx,col in enumerate(sh.columns,1):
            width=min(max(max(len(str(c.value or "")) for c in col)+2,14),36)
            sh.column_dimensions[get_column_letter(idx)].width=width
    meta=wb.create_sheet("Report Notes")
    meta.append(["Field","Value"]); meta.append(["Organisation",user["organisation"]]); meta.append(["Reporting year",year if year is not None else "All years"])
    meta.append(["Scope","Only organisation-scoped V5 management records"]); meta.append(["Note",data["note"]])
    for cell in meta[1]: cell.font=Font(bold=True,color="FFFFFF"); cell.fill=PatternFill("solid",fgColor="17365D")
    stream=BytesIO(); wb.save(stream); stream.seek(0)
    filename=f"Pathfinder_IMPACT_V5_Portfolio_{year or 'AllYears'}.xlsx"
    return StreamingResponse(stream,media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition":f'attachment; filename="{filename}"'})

@router.get("/audit")
def list_audit(user=Depends(require("org_admin","approver","executive_viewer"))):
    c=connect(); rows=c.execute("SELECT action,entity,entity_id,details,created_at FROM audit WHERE org_id=? ORDER BY created_at DESC LIMIT 500",(user["org_id"],)).fetchall(); c.close()
    return [{**dict(r),"details":json.loads(r["details"])} for r in rows]

init_db()
