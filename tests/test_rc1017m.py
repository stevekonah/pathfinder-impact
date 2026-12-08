import shutil
from pathlib import Path
from fastapi.testclient import TestClient
from impact_v5 import security
from main import app

def test_scientific_portfolio(tmp_path,monkeypatch):
    db=tmp_path/'uat.sqlite3'; shutil.copyfile(Path(__file__).resolve().parents[1]/'private_seed/fy26.sqlite3',db)
    monkeypatch.setattr(security,'DB_PATH',str(db))
    with security.connect() as c:
        c.execute('update users set password_hash=? where id=?',(security.pw_hash('test-password-123'),'fy26-admin'))
    client=TestClient(app)
    login=client.post('/api/v5/auth/login',json=dict(organisation_slug='pathfinder-fy26-uat',email='uat-admin@example.invalid',password='test-password-123'))
    assert login.status_code==200,login.text
    h={'Authorization':'Bearer '+login.json()['access_token']}
    url='/api/v5/executive?year=2026'; old=client.get(url,headers=h).json()
    assert client.get(url+'&scientific=true',headers=h).status_code==422
    response=client.get(url+'&scientific=true&pac_share=0',headers=h); assert response.status_code==200,response.text
    d=response.json(); assert d['computed_count']==d['selected_count']==23; assert len(d['totals'])==11
    assert abs(d['totals']['cyp']-4559546.015)<.001
    assert sum(r['services'] for r in d['projects'])==93704
    assert client.get(url,headers=h).json()==old
    assert client.get(url+'&scientific=true&pac_share=0',headers={}).status_code in (401,403)
