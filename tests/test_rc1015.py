import sqlite3,pytest
from impact_v5.backup import backup,restore

def test_backup_restore(tmp_path):
    db=tmp_path/'main.sqlite3'
    for p in [db,tmp_path/'main.sqlite3.profiles-a.sqlite3']:
        with sqlite3.connect(p) as c: c.execute('create table t(x)'); c.execute('insert into t values (42)')
    b=tmp_path/'backup'; r=tmp_path/'restored'
    assert len(backup(db,b))==2
    restore(b,r)
    with sqlite3.connect(r/db.name) as c: assert c.execute('select x from t').fetchone()==(42,)
    with pytest.raises(FileExistsError): restore(b,r)
    (b/db.name).write_bytes(b'corrupt')
    with pytest.raises(ValueError): restore(b,tmp_path/'bad')
