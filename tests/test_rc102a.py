from test_v5_security import client, setup_org
from impact_v5.context import archive_connection

def test_archive(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'archive-org')
    assert client.get('/api/v5/context/archive').status_code==401
    d=client.get('/api/v5/context/archive',headers=h).json()
    assert len(d['sheets'])==116
    assert sum(s['cell_count'] for s in d['sheets'])==339893
    assert d['metadata']['source_sha256']=='cc07b0aeb5f2720a8a91156645461f40fd040b8f313c5e4ba44ee7e5aab236e8'
    s=next(s for s in d['sheets'] if s['name']=='All Country Natl Data_1')
    url='/api/v5/context/archive/'+str(s['id'])
    a=client.get(url+'?limit=2',headers=h).json(); b=client.get(url+'?limit=2&offset=2',headers=h).json()
    assert len(a['records'])==2 and a['records']!=b['records']
    assert client.get(url+'?limit=501',headers=h).status_code==422
    assert client.get('/api/v5/context/archive/999',headers=h).status_code==404

def test_archive_integrity():
    import sqlite3, pytest
    with archive_connection() as db:
        assert db.execute('PRAGMA integrity_check').fetchone()==('ok',)
        assert db.execute('SELECT count(*) FROM cells').fetchone()==(339893,)
        with pytest.raises(sqlite3.OperationalError): db.execute('DELETE FROM cells')
