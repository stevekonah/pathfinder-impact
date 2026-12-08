import sqlite3
from start import initialise

def test_seed_with_existing_legacy(tmp_path, monkeypatch):
    old=tmp_path/'impact_v5.sqlite3'
    old.write_bytes(b'old database untouched')
    monkeypatch.setenv('IMPACT_V5_DB',str(old))
    monkeypatch.delenv('IMPACT_UAT_DB',raising=False)
    monkeypatch.setenv('IMPACT_UAT_PASSWORD','test-password-12345')
    target=initialise()
    assert target != old and old.read_bytes()==b'old database untouched'
    with sqlite3.connect(target) as c:
        assert c.execute('select count(*) from v5_projects').fetchone()[0]==23
    monkeypatch.setenv('IMPACT_UAT_DB',str(target))
    monkeypatch.setenv('IMPACT_V5_DB',str(old))
    assert initialise()==target

def test_version():
    from fastapi.testclient import TestClient
    from main import app
    c=TestClient(app)
    assert 'RC10.17 Final UAT' in c.get('/v5').text
    assert c.get('/api/health').json()['version']=='5.0.0-rc10.17-final-uat'
