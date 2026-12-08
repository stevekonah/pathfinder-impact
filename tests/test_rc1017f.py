import pytest
from impact_v5.survival_preview import reconstruct
from fastapi.testclient import TestClient
from main import app

def test_survival_archive():
    r=reconstruct(854,2026,1000,.005); rows=r['rows']
    assert r['family']=='CD East' and len(rows)==15
    assert rows[0]['users']==pytest.approx(1000*rows[0]['annual_survival'])
    assert all(a['users']>=b['users'] for a,b in zip(rows,rows[1:]))
    assert rows[-1]['age']<50 and rows[-1]['age']+1>=50

def test_zero_and_missing():
    assert all(r['users']==0 for r in reconstruct(854,2026,0)['rows'])
    with pytest.raises(ValueError): reconstruct(-1,2026,100)
    with pytest.raises(ValueError): reconstruct(854,2055,100)

def test_auth():
    assert TestClient(app).post('/api/v5/survival-preview',json={'country_code':854,'year':2026,'services':100,'failure':.005}).status_code in (401,403)
