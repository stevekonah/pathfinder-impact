import pytest, shutil
from fastapi.testclient import TestClient
from main import app
from impact_v5 import security
from impact_v5.planning_data import Dataset, validate, parse_csv
from impact_v5.quick_analysis import catalog

def payload():
    return dict(name='Historical test',country_row=catalog()['countries'][0]['row'],records=[dict(year=2024,method_id=78,quantity=0,provenance='actual',source='HMIS')],history_confirmed=True)

def test_zero(): assert validate(Dataset(**payload())).records[0].quantity==0
@pytest.mark.parametrize('change',[{'population':{2026:0}},{'method_mixes':{2026:{78:.5}}},{'client_profiles':{2026:{'adopters':1}}},{'records':[]}])
def test_invalid(change):
    with pytest.raises(ValueError): validate(Dataset(**{**payload(),**change}))
def test_csv():
    assert parse_csv('year,method_id,quantity,provenance,source\n2024,78,0,actual,HMIS')[0].quantity==0
    with pytest.raises(ValueError): parse_csv('year,method_id,quantity,provenance,source\n2024,78,,actual,HMIS')
def test_persistence(tmp_path,monkeypatch):
    db=tmp_path/'test.sqlite3'; shutil.copyfile('private_seed/fy26.sqlite3',db); monkeypatch.setattr(security,'DB_PATH',str(db))
    with security.connect() as c: c.execute('update users set password_hash=? where id=?',(security.pw_hash('test-password-123'),'fy26-admin'))
    client=TestClient(app); url='/api/v5/planning-data'; assert client.get(url).status_code==401
    login=client.post('/api/v5/auth/login',json=dict(organisation_slug='pathfinder-fy26-uat',email='uat-admin@example.invalid',password='test-password-123')); h={'Authorization':'Bearer '+login.json()['access_token']}
    r=client.post(url,json=payload(),headers=h); assert r.status_code==200,r.text
    sid=r.json()['id']; assert client.get(url+'/'+sid,headers=h).json()['records'][0]['quantity']==0
    assert client.get(url,headers=h).json()[0]['id']==sid
    with security.connect() as c: c.execute('update planning_datasets set user_id=? where id=?',('other',sid))
    assert client.get(url+'/'+sid,headers=h).status_code==404
