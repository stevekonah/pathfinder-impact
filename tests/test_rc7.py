import pytest
from impact_v4.engine import *
@pytest.mark.parametrize('value',[float('nan'),float('inf'),-1])
def test_invalid_services(value):
    with pytest.raises(ValueError): apply_wastage(value,0)
def test_invalid_curve():
    with pytest.raises(ValueError): lapm_cohort_users(100,0,[1,float('nan')],1)
def test_duplicate_methods():
    m=MethodInput('Pills','short_term',{2026:13},units_per_year=13,effectiveness=.91)
    with pytest.raises(ValueError): run_model(Setup(),[m,m],2026,2026)
def test_cohort_aggregation():
    m=MethodInput('Implant','lapm',{2026:100,2027:200},continuation=[1,.8,.6],duration_years=2,median_age=30)
    r=run_model(Setup(),[m],2026,2027)
    assert r['annual'][2026]['users']==pytest.approx(90)
    assert r['annual'][2027]['users']==pytest.approx(250)
    assert sum(x['users'] for c in r['service_lifespan']['Implant'].values() for x in c)==pytest.approx(480)
