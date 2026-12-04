from test_v5_security import client, setup_org
from impact_v5.context import countries, library

def test_country_context(tmp_path, monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'context-org')
    assert client.get('/api/v5/context/countries').status_code==401
    d=client.get('/api/v5/context/countries?q=Burkina',headers=h).json()
    assert d['countries'][0]['code']==854
    p=client.get('/api/v5/context/countries/854',headers=h).json()
    assert p['status']=='original_snapshot_unapproved'
    assert len(p['sections'])==4
    assert all(s['matched_rows']==1 for s in p['sections'])
    r=next(r for r in p['sections'][0]['records'] if r['cell']=='D59')
    assert r['value']==1640339.0000000002 and r['headers'][0]=='WRA'
    assert client.get('/api/v5/context/countries/999999',headers=h).status_code==404
    assert len({c['code'] for c in countries()})==len(countries())
    assert p['metadata']==library()['metadata']

def test_all_country_coverage():
    from impact_v5.context import country_context
    assert len(countries())==198
    for c in countries():
        p=country_context(c['code'])
        assert all(s['matched_rows']==1 for s in p['sections'][:2])
        assert all(len({r['cell'] for r in s['records']})==len(s['records']) for s in p['sections'])
