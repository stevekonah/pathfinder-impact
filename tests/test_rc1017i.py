import json,sqlite3,pytest
from pathlib import Path
from fastapi import HTTPException
from impact_v5 import context_versions as v,security
from impact_v5.unified_engine import calculate,country_code

def test_context_versions(tmp_path,monkeypatch):
    monkeypatch.setattr(security,'DB_PATH',str(tmp_path/'db.sqlite')); security.init_db()
    with security.connect() as c:
        for org in ["a","b"]: c.execute("INSERT INTO organisations VALUES(?,?,?,?,?,?)",(org,org,org,"USD",security.now(),1))
    with sqlite3.connect(Path(__file__).resolve().parents[1]/'private_seed/fy26.sqlite3') as c:
        p=json.loads(c.execute('select payload from v5_projects limit 1').fetchone()[0])
    code=country_code(p); a={'org_id':'a','id':'u'}; b={'org_id':'b','id':'v'}
    data=v.Version(country_code=code,name='Test',source='Illustrative',reference_year=2023,parameters={'comparison_pregnancy_rate':.40})
    first=v.create(data,a); second=v.create(data,a)
    assert second['version']==2 and len(v.listing(a))==2 and not v.listing(b)
    for user,country in [(b,code),(a,code+1)]:
        with pytest.raises(HTTPException): v.resolve(first['id'],user,country)
    context=v.resolve(first['id'],a,code)
    base=calculate(p,2026,0,0); changed=calculate(p,2026,0,0,context)
    assert changed['results']['pregnancies_averted']<base['results']['pregnancies_averted']
    assert changed['results']['cyp']==base['results']['cyp']
    assert changed['reference']['context_version']['id']==first['id']
    assert calculate(p,2026,0,0)['results']==base['results']

def test_validation():
    with pytest.raises(ValueError): v.Parameters(abortion_share=1.2)
    with pytest.raises(ValueError): v.Parameters(unknown=1)
