from test_v5_security import client,setup_org

def test_scope(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'rc5-scope')
    def post(p,d):
        r=client.post('/api/v5/'+p,headers=h,json=d); assert r.status_code==200,r.text; return r.json()
    a=post('units',dict(name='Kenya',unit_type='country'))['id']; b=post('units',dict(name='Uganda',unit_type='country'))['id']; child=post('units',dict(name='FP',unit_type='programme',parent_id=a))['id']
    uid=post('users',dict(email='manager@example.org',password='long-test-password',role='country_manager'))['id']
    token=post('auth/login',dict(organisation_slug='rc5-scope',email='manager@example.org',password='long-test-password'))['access_token']; m={'Authorization':'Bearer '+token}
    assert client.get('/api/v5/scoped-workspace',headers=m).json()['org_units']==[]
    assert client.put('/api/v5/users/'+uid+'/scopes',headers=h,json={'unit_ids':[a]}).status_code==200
    assert {r['id'] for r in client.get('/api/v5/scoped-workspace',headers=m).json()['org_units']}=={a,child}
    for p in ('dashboard','projects','portfolio/export','finance','performance?year=2026'):
        assert client.get('/api/v5/'+p,headers=m).status_code==403
    assert client.get('/api/data/profiles',headers=m).status_code==403
    assert client.put('/api/v5/users/'+uid+'/scopes',headers=m,json={'unit_ids':[b]}).status_code==403

def test_integration_preview(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'rc5-geo')
    uid=client.post('/api/v5/units',headers=h,json={'name':'Kenya','unit_type':'country'}).json()['id']
    assert client.put('/api/v5/geography',headers=h,json={'unit_id':uid,'latitude':-1,'longitude':36}).status_code==200
    assert client.get('/api/v5/geography',headers=h).json()['features'][0]['geometry']['coordinates']==[36,-1]
    assert client.put('/api/v5/geography',headers=h,json={'unit_id':'unknown','latitude':0,'longitude':0}).status_code==404
    v={'dataElement':'A1234567890','orgUnit':'B1234567890','period':'202601','value':12}
    assert client.post('/api/v5/dhis2/preview',headers=h,json={'dataValues':[v]}).json()['count']==1
    assert client.post('/api/v5/dhis2/preview',headers=h,json={'dataValues':[v,v]}).status_code==422
