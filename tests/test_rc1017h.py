import sqlite3,json,pytest
from pathlib import Path
from impact_v5.unified_engine import calculate
from fastapi.testclient import TestClient
from main import app

def test_integrated():
    with sqlite3.connect(Path(__file__).resolve().parents[1]/'private_seed/fy26.sqlite3') as c:
        p=json.loads(c.execute('select payload from v5_projects limit 1').fetchone()[0])
    a=calculate(p,2026,100,0)['results']; b=calculate(p,2026,100,1)['results']
    assert len(a)==11
    assert a['cyp']==b['cyp']
    assert a['unsafe_abortions_averted']-b['unsafe_abortions_averted']==pytest.approx(100*p['setup']['unsafe_abortion_share'])
    assert a['total_dalys_averted']==pytest.approx(a['maternal_dalys_averted']+a['child_dalys_averted'])
    assert a['healthcare_costs_saved']>b['healthcare_costs_saved']

def test_auth():
    assert TestClient(app).post('/api/v5/unified-preview',json={'project_id':'x','year':2026,'services':1,'pac_share':0}).status_code in (401,403)
