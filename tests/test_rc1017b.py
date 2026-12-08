import pytest
from impact_v5.mortality_preview import project_mmr,risk

def test_projection_cap(): assert project_mmr(500,350)[2026]==230

def test_projection_increase(): assert project_mmr(200,300)[2055]==300

def test_projection_floor(): assert project_mmr(100,5)[2055]==5

def test_outcome_accounting():
    assert risk(100,0,0,0,0,0,0,0)==pytest.approx(.001)

def test_invalid_risk():
    with pytest.raises(ValueError): risk(100,0,1.1,0,0,0,0,0)
