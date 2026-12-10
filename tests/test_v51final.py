import shutil
from pathlib import Path
from fastapi.testclient import TestClient
from impact_v5 import security
from impact_v5.quick_analysis import catalog
from main import app

def test_snapshot_roundtrip(tmp_path,monkeypatch):
    db=tmp_path/'uat.sqlite3';shutil.copyfile(Path('private_seed/fy26.sqlite3'),db)
    monkeypatch.setattr(security,'DB_PATH',str(db))
    with security.connect() as c:
        c.execute('update users set password_hash=? where id=?',(security.pw_hash('test-password-123'),'fy26-admin'))
    client=TestClient(app)
    login=client.post('/api/v5/auth/login',json=dict(organisation_slug='pathfinder-fy26-uat',email='uat-admin@example.invalid',password='test-password-123'))
    assert login.status_code==200
    h={'Authorization':'Bearer '+login.json()['access_token']}
    url='/api/v5/quick-analysis/saved'
    row=next(c['row'] for c in catalog()['countries'] if c['name']=='Burkina Faso')
    p=dict(name='Test snapshot',country_row=row,year=2026,horizon='life',quantities={78:1000},services=0,pac_share=0)
    assert client.get(url).status_code==401
    r=client.post(url,json=p,headers=h);assert r.status_code==200,r.text
    d=r.json();assert d['results']['cyp']==3800
    assert client.get(url+'/'+d['id'],headers=h).json()==d
    assert client.get(url,headers=h).json()[0]['id']==d['id']
    assert client.get(url+'/missing',headers=h).status_code==404
    with security.connect() as c:
        c.execute('update quick_snapshots set user_id=? where id=?',('other-user',d['id']))
    assert client.get(url+'/'+d['id'],headers=h).status_code==404
    assert client.get(url,headers=h).json()==[]
