import pytest
from impact_v5.national_planning import Plan,plan,catalog
from fastapi.testclient import TestClient
from main import app
@pytest.fixture(scope='module')
def inputs():
    return dict(country_row=next(c['row'] for c in catalog()['countries'] if c['name']=='Burkina Faso'),baseline_year=2026,target_year=2028,population={2026:100000,2027:102000,2028:104000},baseline_cpr={78:.1,95:.2},method_mix={78:.4,95:.6},goal='cpr',increase=5)
def test_cpr(inputs):
    r=plan(Plan(**inputs)); assert r['baseline_users']==pytest.approx(30000); assert r['years'][-1]['achieved_users']==pytest.approx(36400); assert r['years'][1]['continuing_users']>r['years'][0]['continuing_users']; assert len(r['years'][0]['service_lifespan_impacts'])==11
    assert len(r['history'])==5

def test_additional(inputs):
    r=plan(Plan(**{**inputs,'goal':'additional_users','increase':5000})); assert r['years'][-1]['achieved_users']==pytest.approx(35000)
@pytest.mark.parametrize('override',[{'method_mix':{78:.5}},{'increase':100},{'population':{2026:100000}},{'baseline_cpr':None,'historical_services':{2026:{78:1000}}}])
def test_invalid(inputs,override):
    with pytest.raises(ValueError): plan(Plan(**{**inputs,**override}))
def test_auth():
    assert TestClient(app).post('/api/v5/national-planning',json={}).status_code==401
def test_history(inputs):
    r=plan(Plan(**{**inputs,'baseline_cpr':None,'historical_services':{2025:{78:1000},2026:{95:4000}},'history_confirmed':True})); assert r['baseline_source']=='user_confirmed_history'; assert r['years'][0]['continuing_users']>0
