import pytest
from fastapi.testclient import TestClient
import impact_v5.security as security
from main import app

client=TestClient(app)

def setup_org(tmp_path, monkeypatch, slug):
    monkeypatch.setattr(security,"DB_PATH",str(tmp_path/f"{slug}.sqlite3"))
    security.init_db()
    monkeypatch.setenv("IMPACT_V5_BOOTSTRAP_KEY","test-bootstrap-secret")
    r=client.post("/api/v5/bootstrap",json={
        "bootstrap_key":"test-bootstrap-secret","organisation_name":f"Organisation {slug}",
        "slug":slug,"currency":"USD","admin_email":"admin@example.org",
        "admin_password":"correct-horse-battery-staple"
    })
    assert r.status_code==200, r.text
    login=client.post("/api/v5/auth/login",json={"organisation_slug":slug,"email":"admin@example.org","password":"correct-horse-battery-staple"})
    assert login.status_code==200, login.text
    return {"Authorization":"Bearer "+login.json()["access_token"]}

def test_v5_auth_hierarchy_targets_finance_issues_and_dashboard(tmp_path,monkeypatch):
    headers=setup_org(tmp_path,monkeypatch,"alpha-org")
    root=client.post("/api/v5/units",headers=headers,json={"name":"Global","unit_type":"global"})
    assert root.status_code==200,root.text
    region=client.post("/api/v5/units",headers=headers,json={"name":"East Africa","unit_type":"region","parent_id":root.json()["id"]})
    assert region.status_code==200
    country=client.post("/api/v5/units",headers=headers,json={"name":"Uganda","unit_type":"country","parent_id":region.json()["id"]})
    assert country.status_code==200
    bad=client.post("/api/v5/units",headers=headers,json={"name":"Bad","unit_type":"programme","parent_id":root.json()["id"]})
    assert bad.status_code==400
    target=client.post("/api/v5/targets",headers=headers,json={"unit_id":country.json()["id"],"programme":"EMPOWER","indicator":"Facilities mentored","year":2026,"target":500,"unit":"facilities"})
    assert target.status_code==200,target.text
    finance=client.post("/api/v5/finance",headers=headers,json={"unit_id":country.json()["id"],"programme":"EMPOWER","year":2026,"budget":1000000,"actual":400000,"commitments":100000,"currency":"USD"})
    assert finance.status_code==200,finance.text
    issue=client.post("/api/v5/issues",headers=headers,json={"unit_id":country.json()["id"],"title":"Missing source records","description":"Several monthly source records are missing.","category":"data_quality","severity":"high"})
    assert issue.status_code==200,issue.text
    dash=client.get("/api/v5/dashboard?year=2026",headers=headers).json()
    assert dash["organisation_units"]==3
    assert dash["targets"]["indicator_targets"]==1
    assert dash["finance"]["utilisation_rate"]==0.4
    assert dash["issues"]["open"]==1
    portfolio=client.get("/api/v5/portfolio?year=2026",headers=headers).json()
    assert portfolio["unit_count"]==3
    uganda_row=next(x for x in portfolio["units"] if x["name"]=="Uganda")
    assert uganda_row["budget"]==1000000
    tree=client.get("/api/v5/hierarchy",headers=headers).json()
    assert tree[0]["children"][0]["children"][0]["name"]=="Uganda"
    report=client.get("/api/v5/portfolio/export?year=2026",headers=headers)
    assert report.status_code==200
    assert "spreadsheetml" in report.headers["content-type"]
    resolved=client.patch("/api/v5/issues/"+issue.json()["id"],headers=headers,json={"status":"resolved","owner":"Country MEL lead"})
    assert resolved.status_code==200
    assert client.get("/api/v5/issues?status=resolved",headers=headers).json()[0]["id"]==issue.json()["id"]

def test_v5_tenant_isolation_and_role_enforcement(tmp_path,monkeypatch):
    h1=setup_org(tmp_path,monkeypatch,"tenant-one")
    one=client.post("/api/v5/units",headers=h1,json={"name":"Global","unit_type":"global"}).json()
    monkeypatch.setenv("IMPACT_V5_BOOTSTRAP_KEY","test-bootstrap-secret")
    created=client.post("/api/v5/bootstrap",json={
        "bootstrap_key":"test-bootstrap-secret","organisation_name":"Organisation tenant-two",
        "slug":"tenant-two","currency":"USD","admin_email":"admin@example.org",
        "admin_password":"correct-horse-battery-staple"
    })
    assert created.status_code==200
    login=client.post("/api/v5/auth/login",json={"organisation_slug":"tenant-two","email":"admin@example.org","password":"correct-horse-battery-staple"})
    h2={"Authorization":"Bearer "+login.json()["access_token"]}
    assert client.get("/api/v5/units",headers=h2).json()==[]
    assert client.get("/api/v5/units",headers=h1).status_code==200
    assert client.get("/api/v5/units",headers=h1).json()==[{
        "id":one["id"],"parent_id":None,"name":"Global","unit_type":"global","code":None,"active":1
    }]

def test_v5_auth_required_and_bootstrap_closed_without_secret(tmp_path,monkeypatch):
    monkeypatch.setattr(security,"DB_PATH",str(tmp_path/"closed.sqlite3"))
    monkeypatch.delenv("IMPACT_V5_BOOTSTRAP_KEY",raising=False)
    security.init_db()
    assert client.get("/api/v5/units").status_code==401
    r=client.post("/api/v5/bootstrap",json={"bootstrap_key":"x","organisation_name":"No","slug":"no-org","admin_email":"a@example.org","admin_password":"correct-horse-battery-staple"})
    assert r.status_code==503


def test_v5_role_restrictions_for_finance_and_user_admin(tmp_path,monkeypatch):
    admin=setup_org(tmp_path,monkeypatch,"role-check")
    created=client.post("/api/v5/users",headers=admin,json={
        "email":"mel@example.org","password":"long-password-for-mel","role":"mel_officer"
    })
    assert created.status_code==200,created.text
    login=client.post("/api/v5/auth/login",json={
        "organisation_slug":"role-check","email":"mel@example.org","password":"long-password-for-mel"
    })
    mel={"Authorization":"Bearer "+login.json()["access_token"]}
    assert client.get("/api/v5/users",headers=mel).status_code==403
    assert client.post("/api/v5/targets",headers=mel,json={
        "programme":"FP","indicator":"Clients reached","year":2026,"target":100,"unit":"clients"
    }).status_code==200
    assert client.post("/api/v5/finance",headers=mel,json={
        "programme":"FP","year":2026,"budget":1000,"actual":100,"commitments":0,"currency":"USD"
    }).status_code==403

def test_v5_rejects_cross_organisation_unit_reference(tmp_path,monkeypatch):
    admin_one=setup_org(tmp_path,monkeypatch,"scope-one")
    unit=client.post("/api/v5/units",headers=admin_one,json={"name":"Global","unit_type":"global"}).json()
    monkeypatch.setenv("IMPACT_V5_BOOTSTRAP_KEY","test-bootstrap-secret")
    created=client.post("/api/v5/bootstrap",json={
        "bootstrap_key":"test-bootstrap-secret","organisation_name":"Second Org",
        "slug":"scope-two","currency":"USD","admin_email":"admin@example.org",
        "admin_password":"correct-horse-battery-staple"
    })
    assert created.status_code==200
    login=client.post("/api/v5/auth/login",json={"organisation_slug":"scope-two","email":"admin@example.org","password":"correct-horse-battery-staple"})
    admin_two={"Authorization":"Bearer "+login.json()["access_token"]}
    response=client.post("/api/v5/targets",headers=admin_two,json={
        "unit_id":unit["id"],"programme":"FP","indicator":"Clients reached","year":2026,"target":100,"unit":"clients"
    })
    assert response.status_code==400


def test_v5_calculation_is_saved_and_scoped_to_organisation(tmp_path,monkeypatch):
    admin=setup_org(tmp_path,monkeypatch,"calc-tenant")
    payload={
        "project_name":"V5 Uganda test","country":"Uganda","start_year":2026,"end_year":2026,
        "setup":{"comparison_pregnancy_rate":0.44},
        "methods":[{
            "method_name":"Condoms","category":"short_term","services":{"2026":10000},
            "wastage_rate":0,"units_per_year":100,"effectiveness":0.82
        }]
    }
    result=client.post("/api/v5/calculate",headers=admin,json=payload)
    assert result.status_code==200,result.text
    assert result.json()["project"]["id"]
    pid=result.json()["project"]["id"]
    assert result.json()["annual"]["2026"]["pregnancies_averted"]>0
    assert client.get("/api/v5/projects",headers=admin).json()[0]["id"]==pid
    saved=client.get("/api/v5/projects/"+pid,headers=admin)
    assert saved.status_code==200
    assert saved.json()["input"]["country"]=="Uganda"
    portfolio=client.get("/api/v5/portfolio?year=2026",headers=admin).json()
    assert portfolio["scenario_count"]==1
    assert portfolio["scenario_totals"]["pregnancies_averted"]>0

def test_rc2_legacy_routes_closed_and_profiles_isolated(tmp_path, monkeypatch):
    h1=setup_org(tmp_path,monkeypatch,'rc2-one')
    assert client.get('/api/projects').status_code==401
    assert client.get('/api/projects',headers=h1).status_code==410
    assert client.get('/api/data/profiles').status_code==401
    assert client.get('/api/reference/library').status_code==401
    profile={'scope':'country','country':'Uganda','profile_name':'RC2','actor':'forged', 'data':[{'key':'comparison_pregnancy_rate','value':0.31,'unit':'proportion','reference_year':'2025','source':'test'}]}
    r=client.post('/api/data/profiles',headers=h1,json=profile); assert r.status_code==200,r.text
    pid=r.json()['id']
    assert client.get('/api/data/profiles/'+pid,headers=h1).json()['created_by']=='admin@example.org'
    assert client.post('/api/data/profiles/'+pid+'/approve',headers=h1,json={'actor':'forged'}).status_code==200
    assert client.post('/api/v5/bootstrap',json={'bootstrap_key':'test-bootstrap-secret','organisation_name':'Second','slug':'rc2-two','admin_email':'other@example.org','admin_password':'correct-horse-battery-staple'}).status_code==200
    login=client.post('/api/v5/auth/login',json={'organisation_slug':'rc2-two','email':'other@example.org','password':'correct-horse-battery-staple'})
    h2={'Authorization':'Bearer '+login.json()['access_token']}
    assert client.get('/api/data/profiles',headers=h2).json()==[]
    assert client.get('/api/data/profiles/'+pid+'/export',headers=h2).status_code==404
    assert client.post('/api/data/profiles/'+pid+'/approve',headers=h2,json={}).status_code==404
    payload={'project_name':'test','country':'Uganda','start_year':2026,'end_year':2026,'setup':{'comparison_pregnancy_rate':0.44},'methods':[{'method_name':'Condoms','category':'short_term','services':{'2026':10000},'units_per_year':100,'effectiveness':0.82}]}
    for headers,expected in [(h1,0.31),(h2,0.44)]:
        r=client.post('/api/v5/calculate',headers=headers,json=payload); assert r.status_code==200,r.text
        saved=client.get('/api/v5/projects/'+r.json()['project']['id'],headers=headers).json()
        assert saved['input']['setup']['comparison_pregnancy_rate']==expected
    assert client.get('/api/data/profiles',headers={'Authorization':'Bearer '}).status_code==401

def test_rc2_profile_roles_and_logout(tmp_path,monkeypatch):
    admin=setup_org(tmp_path,monkeypatch,'rc2-roles')
    assert client.post('/api/v5/users',headers=admin,json={'email':'viewer@example.org','password':'long-viewer-password','role':'executive_viewer'}).status_code==200
    login=client.post('/api/v5/auth/login',json={'organisation_slug':'rc2-roles','email':'viewer@example.org','password':'long-viewer-password'})
    viewer={'Authorization':'Bearer '+login.json()['access_token']}
    assert client.get('/api/data/profiles',headers=viewer).status_code==200
    assert client.post('/api/data/profiles',headers=viewer,json={}).status_code==403
    assert client.post('/api/data/profiles/unknown/approve',headers=viewer,json={}).status_code==403
    assert client.post('/api/v5/auth/logout',headers=viewer).status_code==200
    assert client.get('/api/data/profiles',headers=viewer).status_code==401
