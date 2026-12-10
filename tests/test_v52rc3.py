import pytest
from impact_v5.organisation_planning import OrganisationPlan, organisation_plan
from impact_v5.quick_analysis import catalog
from fastapi.testclient import TestClient
from main import app
@pytest.fixture(scope='module')
def inputs():
    return dict(country_row=next(c['row'] for c in catalog()['countries'] if c['name']=='Burkina Faso'),baseline_year=2026,target_year=2028,population={2026:100000,2027:102000,2028:104000},historical_services={2026:{95:4000}},history_confirmed=True,baseline_contribution_confirmed=True,method_mix={78:.4,95:.6},goal='additional_users',increase=1000,client_profiles={y:dict(adopters=.4,continuers=.11,provider_changers=.49) for y in (2027,2028)})
def test_plan(inputs):
    r=organisation_plan(OrganisationPlan(**inputs)); assert r['years'][-1]['contribution_users']>=2000-1e-7
    for row in r['years']:
        assert row['programme_users']>=row['contribution_users']; assert row['contribution_residual']>=-1e-7; assert len(row['service_lifespan_impacts'])==11
@pytest.mark.parametrize('override',[{'baseline_contribution_confirmed':False},{'client_profiles':{}},{'client_profiles':{2027:dict(adopters=0,continuers=.5,provider_changers=.5)}},{'client_profiles':{2027:dict(adopters=.4,continuers=.4,provider_changers=.4)}}])
def test_invalid(inputs,override):
    with pytest.raises(ValueError): organisation_plan(OrganisationPlan(**{**inputs,**override}))
def test_auth():
    assert TestClient(app).post('/api/v5/organisation-planning',json={}).status_code==401
