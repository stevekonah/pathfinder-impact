import pytest
from impact_v4.engine import permanent_cohort_users, fertility_discount, lapm_cohort_users

def test_permanent_survival_and_age_out():
    assert permanent_cohort_users(100,.1,[.9,.8,.7],48)==pytest.approx([81,64.8])
    assert fertility_discount(49)==.112
    assert fertility_discount(50)==0

@pytest.mark.parametrize('age,curve',[(48,[.9]),(14,[1]*36),(50,[1]),(49,[1,1.1])])
def test_invalid_permanent_assumptions(age,curve):
    with pytest.raises(ValueError): permanent_cohort_users(100,0,curve,age)

def test_provisional_sdm_continuation_arithmetic():
    assert lapm_cohort_users(100,0,[1,.6,.2],2)==pytest.approx([80,40])
