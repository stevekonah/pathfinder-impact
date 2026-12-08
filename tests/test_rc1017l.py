import pytest
from impact_v5.cost_engine import estimate

def test_birth_cost_basis():
    a=estimate(854,1000,500,200,100,20)
    for x in a['components']:
        col=x['source_columns'][0]
        if col in (8,9,10,11,12,13,14,15,16,17,18,20,22):
            assert x['eligible_outcomes']==pytest.approx(500/.98)
        if col>=23: assert x['eligible_outcomes']==500
    with pytest.raises(ValueError): estimate(854,1000,500,200,100,1000)
