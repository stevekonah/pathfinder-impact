import pytest
from impact_v4.engine import Setup,MethodInput,run_model

def test_lifetime_outcomes():
    s=Setup(abortion_share=.4,unsafe_abortion_share=.5,healthcare_cost_per_pregnancy=10)
    m=MethodInput('implant','lapm',{2026:100},continuation=[1,.8,.6],duration_years=2,median_age=30,cyp_factor=3)
    r=run_model(s,[m],2026,2026)
    a=r['lifetime_by_provision_year'][2026]
    assert a['pregnancies_averted']>r['annual'][2026]['pregnancies_averted']
    assert a['abortions_averted']==pytest.approx(a['pregnancies_averted']*.4)
    assert a['unsafe_abortions_averted']==pytest.approx(a['abortions_averted']*.5)
    assert a['healthcare_costs_saved']==pytest.approx(a['pregnancies_averted']*10)
    assert a['cyp']==300
    assert 'maternal_deaths_averted' not in a

def test_span_limit():
    with pytest.raises(ValueError):run_model(Setup(),[],2000,2051)
