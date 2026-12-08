import pytest
from impact_v5.cost_engine import estimate
from fastapi.testclient import TestClient
from main import app

def test_cost_components():
    r=estimate(854,1000,500,200,100)
    assert len(r['components'])==24
    assert r['sac_cost_gbp']==pytest.approx(100*.42*29.447937620514015*1.27*.81)
    assert r['healthcare_costs_saved']==pytest.approx(sum(x['cost_gbp'] for x in r['components'])+r['sac_cost_gbp'])

def test_zero_invalid():
    assert estimate(854,0,0,0,0)['healthcare_costs_saved']==0
    with pytest.raises(ValueError): estimate(854,1,2,0,0)

def test_auth():
    assert TestClient(app).post('/api/v5/cost-preview',json={'project_id':'x','year':2026,'services':1,'pac_share':0}).status_code in (401,403)
