import pytest, shutil
from fastapi.testclient import TestClient
from main import app
from impact_v5 import security
from impact_v5.quick_analysis import catalog
from impact_v5.planning_data import Dataset
from impact_v5.planning_workflow import Request, solve

def data():
    return dict(name='Synthetic plan',country_row=next(c['row'] for c in catalog()['countries'] if c['name']=='Burkina Faso'),records=[dict(year=2026,method_id=95,quantity=4000,provenance='actual',source='Synthetic')],history_confirmed=True,population={2026:100000,2027:102000,2028:104000},market_sizes={2026:10000,2027:11000,2028:12000},method_mixes={2027:{78:.4,95:.6},2028:{78:.4,95:.6}},client_profiles={2027:dict(adopters=.4,continuers=.11,provider_changers=.49),2028:dict(adopters=.4,continuers=.11,provider_changers=.49)},assumption_source='Synthetic')
def request(**kw):
    return Request(**dict(dataset_id='test',baseline_year=2026,target_year=2028,perspective='organisation',goal='fp',increase=5,**kw))
def test_market():
    r=solve(Dataset(**data()),request()); assert r['years'][-1]['achieved_share']==pytest.approx(.15)
def test_varying_mix_rejected():
    d=data();d['method_mixes'][2028]={95:1}
    with pytest.raises(ValueError,match='varying mixes'): solve(Dataset(**d),request())
def test_owned_workflow(tmp_path,monkeypatch):
    db=tmp_path/'test.sqlite3';shutil.copyfile('private_seed/fy26.sqlite3',db);monkeypatch.setattr(security,'DB_PATH',str(db))
    with security.connect() as c:c.execute('update users set password_hash=? where id=?',(security.pw_hash('test-password-123'),'fy26-admin'))
    client=TestClient(app);url='/api/v5/planning-workflow';assert client.post(url,json={}).status_code==401
    login=client.post('/api/v5/auth/login',json=dict(organisation_slug='pathfinder-fy26-uat',email='uat-admin@example.invalid',password='test-password-123'));h={'Authorization':'Bearer '+login.json()['access_token']}
    saved=client.post('/api/v5/planning-data',json=data(),headers=h);assert saved.status_code==200,saved.text
    p=request().model_dump();p['dataset_id']=saved.json()['id'];r=client.post(url,json=p,headers=h);assert r.status_code==200,r.text;assert r.json()['years'][-1]['achieved_share']==pytest.approx(.15)
    with security.connect() as c:c.execute('update planning_datasets set user_id=? where id=?',('other',p['dataset_id']))
    assert client.post(url,json=p,headers=h).status_code==404
