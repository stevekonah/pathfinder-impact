import pytest
from impact_v4.engine import Setup, MethodInput, short_term_users, short_term_pregnancies_averted, lapm_cohort_users, birth_coefficient, run_model

def test_short_term_reference_case():
    users=short_term_users(98000,0,98)
    assert users==pytest.approx(1000)
    assert short_term_pregnancies_averted(users,.44,.82)==pytest.approx(260)

def test_wastage(): assert short_term_users(1000,.1,10)==pytest.approx(90)

def test_lapm_cohort_users_from_methodology_example():
    assert lapm_cohort_users(1000,0,[1,.87,.76,.67,.58,.51],5)==pytest.approx([935,815,715,625,545])

def test_birth_coefficient_reference():
    s=Setup(abortion_share=.299330676152413,miscarriages_per_abortion=.0660966233097184,miscarriages_per_late_pregnancy=.201765447667087,stillbirth_rate_per_1000=14.4)
    assert birth_coefficient(s)==pytest.approx(.5584116603587252,rel=1e-10)

def test_annual_and_lifespan_are_distinct():
    s=Setup(comparison_pregnancy_rate=.44)
    m=MethodInput('Implant','lapm',{2024:1000},continuation=[1,.87,.76,.67,.58,.51],duration_years=5,median_age=30)
    r=run_model(s,[m],2024,2026)
    assert r['annual'][2024]['users']==pytest.approx(935)
    assert r['annual'][2025]['users']==pytest.approx(815)
    assert r['service_lifespan']['Implant'][2024][-1]['year']==2028
    assert r['service_lifespan']['Implant'][2024][0]['pregnancies_averted']>0

def test_missing_lapm_assumptions_rejected():
    with pytest.raises(ValueError): run_model(Setup(),[MethodInput('IUD','lapm',{2024:1})],2024,2024)

def test_provider_changers_excluded_incremental():
    s=Setup()
    m=MethodInput('Condoms','short_term',{2024:98000},units_per_year=98,effectiveness=.82,adopter_share=.4,continuer_share=.35,provider_changer_share=.25)
    r=run_model(s,[m],2024,2024)
    assert r['annual'][2024]['pregnancies_averted']==pytest.approx(260)
    assert r['annual'][2024]['incremental_pregnancies_averted']==pytest.approx(195)

def test_cyp_calculation_is_optional_and_uses_wastage_adjusted_units():
    m=MethodInput('Condoms','short_term',{2024:100000},wastage_rate=.05,units_per_year=98,effectiveness=.82,cyp_factor=.1)
    r=run_model(Setup(),[m],2024,2024)
    assert r['annual'][2024]['cyp']==pytest.approx(9500)
    assert r['annual'][2024]['incremental_cyp']==pytest.approx(9500)

def test_cyp_absent_is_zero_and_not_assumed():
    m=MethodInput('Condoms','short_term',{2024:1000},units_per_year=98,effectiveness=.82)
    r=run_model(Setup(),[m],2024,2024)
    assert r['annual'][2024]['cyp']==0
