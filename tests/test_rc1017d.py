from impact_v5 import research_profiles as r,security

def test_versions_and_isolation(tmp_path,monkeypatch):
    monkeypatch.setattr(security,'DB_PATH',str(tmp_path/'research.db')); security.init_db()
    with security.connect() as c:
        for org in ['a','b']: c.execute('INSERT INTO organisations VALUES(?,?,?,?,?,?)',(org,org,org,'USD',security.now(),1))
    a={'org_id':'a','id':'u'}; b={'org_id':'b','id':'v'}
    p=r.Profile(name='test',source='source',unsafe_share=.8,fatality=100,yll=50,yld_ratio=.1)
    assert r.create(p,a)['version']==1
    assert r.create(p,a)['version']==2
    assert len(r.list_profiles(a))==2
    assert r.list_profiles(b)==[]
