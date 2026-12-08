import pytest
from impact_v5.abortion_health import estimate

def test_sac():
    r=estimate(100,0,.8,1000,50,.1)
    assert r['total_maternal_deaths_averted']==pytest.approx(.8)
    assert r['total_maternal_dalys_averted']==pytest.approx(44)
def test_pac():
    r=estimate(100,1,.8,1000,50,.1)
    assert r['allocation']['sac_unsafe']==0
    assert r['total_maternal_deaths_averted']==1
def test_invalid():
    with pytest.raises(ValueError): estimate(100,0,.8,-1,50,.1)
