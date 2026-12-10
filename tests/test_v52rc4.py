import pytest
from impact_v5.market_planning import MarketPlan, market_plan
from impact_v5.quick_analysis import catalog
from fastapi.testclient import TestClient
from main import app
@pytest.fixture
def inputs():
    return dict(country_row=next(c['row'] for c in catalog()['countries'] if c['name']=='Burkina Faso'),baseline_year=2026,target_year=2028,market_size={2026:10000,2027:11000,2028:12000},increase_pp=5,denominator_source='synthetic',market_type='fp',population={2026:100000,2027:102000,2028:104000},historical_services={2026:{95:4000}},history_confirmed=True,method_mix={78:.4,95:.6})
def test_fp(inputs):
    r=market_plan(MarketPlan(**inputs)); assert r['baseline_share']==pytest.approx(.1); assert r['years'][-1]['achieved_share']==pytest.approx(.15); assert len(r['years'][-1]['service_lifespan_impacts'])==11
@pytest.mark.parametrize('kind',['sac','pac'])
def test_abortion(inputs,kind):
    r=market_plan(MarketPlan(**{**inputs,'market_type':kind,'baseline_services':1000,'historical_services':None,'method_mix':{}})); assert r['years'][-1]['target_services']==pytest.approx(1800); assert len(r['years'][-1]['service_lifespan_impacts'])==11
@pytest.mark.parametrize('override',[{'market_size':{2026:10000,2027:0,2028:12000}},{'increase_pp':100},{'history_confirmed':False}])
def test_invalid(inputs,override):
    with pytest.raises(ValueError): market_plan(MarketPlan(**{**inputs,**override}))
def test_auth():
    assert TestClient(app).post('/api/v5/market-planning',json={}).status_code==401
