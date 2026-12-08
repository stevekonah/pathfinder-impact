import pytest
from impact_v4.engine import Setup,MethodInput
from impact_v5.scenarios import sensitivity
from test_v5_security import client,setup_org

def test_sensitivity_horizons_and_no_mutation():
    m=MethodInput('implant','lapm',{2026:100},continuation=[1,1,1],duration_years=2,median_age=30)
    r=sensitivity(Setup(),[m],2026,2026,[0,1,2])
    assert r['baseline']['annual']['users']==100
    assert r['baseline']['lifetime']['pregnancies_averted']==pytest.approx(2*r['baseline']['annual']['pregnancies_averted'])
    assert r['cases'][0]['totals']['annual']['users']==0
    assert r['cases'][2]['difference_from_baseline']['annual']['users']==100
    assert m.services=={2026:100}

@pytest.mark.parametrize('f',[-1,11,float('nan')])
def test_invalid_factor(f):
    with pytest.raises(ValueError): sensitivity(Setup(),[],2026,2026,[f])

def test_authenticated_sensitivity(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'sensitivity')
    payload={'setup':{},'methods':[{'method_name':'Pills','category':'short_term','services':{'2026':100},'units_per_year':1,'effectiveness':.96}],'start_year':2026,'end_year':2027,'factors':[1,2]}
    assert client.post('/api/v5/scenario-sensitivity',json=payload).status_code==401
    r=client.post('/api/v5/scenario-sensitivity',headers=h,json=payload)
    assert r.status_code==200,r.text
    assert r.json()['cases'][1]['totals']['annual']['pregnancies_averted']==pytest.approx(80)
