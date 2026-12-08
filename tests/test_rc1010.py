import pytest
from impact_v4.engine import Setup,MethodInput,run_model,birth_coefficient

def test_hand_calculated_downstream_case():
    # 100 users, 44 comparison pregnancies minus 4 failures = 40.
    s=Setup(abortion_share=.25,unsafe_abortion_share=.4,miscarriages_per_abortion=0,miscarriages_per_late_pregnancy=0,stillbirth_rate_per_1000=0,maternal_death_risk_by_year={2026:.002},maternal_yll_per_death=50,maternal_yld_to_yll_ratio=.1,pbi_deaths_per_birth=.01,pbi_yll_per_death=60)
    m=MethodInput('Pills','short_term',{2026:100},units_per_year=1,effectiveness=.96)
    r=run_model(s,[m],2026,2026)['lifetime_by_provision_year'][2026]
    expected={'pregnancies_averted':40,'births_averted':30,'abortions_averted':10,'unsafe_abortions_averted':4,'safe_abortions_averted':6,'maternal_deaths_averted':.08,'maternal_dalys_averted':4.4,'child_deaths_averted':.3,'child_dalys_averted':18,'total_dalys_averted':22.4}
    for k,v in expected.items(): assert r[k]==pytest.approx(v)

def test_impossible_birth_share():
    with pytest.raises(ValueError): birth_coefficient(Setup(abortion_share=.9,miscarriages_per_abortion=.5,miscarriages_per_late_pregnancy=0,stillbirth_rate_per_1000=0))

@pytest.mark.parametrize('key',['maternal_yll_per_death','maternal_yld_to_yll_ratio','pbi_deaths_per_birth','pbi_yll_per_death'])
def test_negative_downstream_assumption(key):
    with pytest.raises(ValueError): run_model(Setup(**{key:-1}),[],2026,2026)
