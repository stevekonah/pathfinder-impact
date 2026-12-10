import pytest,json,sqlite3
from pathlib import Path
from impact_v4.engine import Setup,MethodInput,run_model
from impact_v5.unified_engine import calculate,annual_calculate

def test_window_invariance():
    m=MethodInput('Implant','lapm',{2024:1000,2025:2000,2026:3000},continuation=[1,.8,.6,.4],duration_years=3,median_age=30)
    a=run_model(Setup(),[m],2024,2026); b=run_model(Setup(),[m],2026,2026)
    assert a['annual'][2026]==b['annual'][2026]
    assert b['annual'][2026]['users']==4600
    assert a['lifetime_by_provision_year'][2026]==b['lifetime_by_provision_year'][2026]

def test_annual_slice():
    with sqlite3.connect(Path(__file__).resolve().parents[1]/'private_seed/fy26.sqlite3') as c:
        p=json.loads(c.execute('select payload from v5_projects limit 1').fetchone()[0])
    a=annual_calculate(p,2026,100,0); b=calculate(p,2026,100,0)
    assert a['status']=='partial_annual_estimate'
    assert a['results']['cyp']==b['results']['cyp']
    assert a['results']['pregnancies_averted']<=b['results']['pregnancies_averted']
    assert a['results']['pregnancies_averted']==pytest.approx(sum(x['pregnancies_averted'] for m in b['methods'] for x in m['rows'] if x['year']==2026))
