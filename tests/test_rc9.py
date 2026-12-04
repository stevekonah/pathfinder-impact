from impact_v4.engine import Setup, MethodInput, run_model
import pytest

def test_lifetime_maternal_risk_by_impact_year():
    m=MethodInput('implant','lapm',{2026:100},continuation=[1,1,1],duration_years=2,median_age=30)
    setup=Setup(maternal_death_risk_by_year={2026:.002,2027:.001},maternal_yll_per_death=50,maternal_yld_to_yll_ratio=.1)
    result=run_model(setup,[m],2026,2026)['lifetime_by_provision_year'][2026]
    assert result['maternal_deaths_averted']==pytest.approx(100*.44*1.1471*.003)
    assert result['maternal_dalys_averted']==pytest.approx(result['maternal_deaths_averted']*55)
    setup.maternal_death_risk_by_year.pop(2027)
    assert 'maternal_deaths_averted' not in run_model(setup,[m],2026,2026)['lifetime_by_provision_year'][2026]
