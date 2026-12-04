from test_v5_security import client,setup_org

def test_scoped_operations(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'rc6-scope')
    def post(path,data,headers=h,code=200):
        r=client.post('/api/v5/'+path,headers=headers,json=data); assert r.status_code==code,r.text; return r.json()
    a=post('units',dict(name='Kenya',unit_type='country'))['id']; b=post('units',dict(name='Uganda',unit_type='country'))['id']; p=post('units',dict(name='FP',unit_type='programme',parent_id=a))['id']
    uid=post('users',dict(email='manager@example.org',password='long-test-password',role='country_manager'))['id']
    m={'Authorization':'Bearer '+post('auth/login',dict(organisation_slug='rc6-scope',email='manager@example.org',password='long-test-password'))['access_token']}
    assert client.put('/api/v5/users/'+uid+'/scopes',headers=h,json={'unit_ids':[a]}).status_code==200
    target=dict(unit_id=p,programme='FP',indicator='users',year=2026,target=100,unit='count')
    post('scoped-workspace/targets',target,m); post('scoped-workspace/targets',{**target,'unit_id':b},m,404)
    payload=dict(unit_id=p,project_name='Scoped FP',country='Kenya',start_year=2026,end_year=2026,setup={'comparison_pregnancy_rate':.44},methods=[dict(method_name='Pills',category='short_term',services={'2026':1300},units_per_year=13,effectiveness=.91)])
    post('scoped-workspace/scenarios',{**payload,'unit_id':b},m,404)
    sid=post('scoped-workspace/scenarios',payload,m)['id']; selection=dict(unit_id=p,programme='FP',year=2026,scenario_id=sid)
    post('reporting-selection',selection,h,409)
    post('scoped-workspace/reviews/'+sid,{'action':'submit'},m)
    post('scoped-workspace/reviews/'+sid,{'action':'approve'},m,409)
    post('scoped-workspace/reviews/'+sid,{'action':'return'},h)
    post('scoped-workspace/reviews/'+sid,{'action':'submit'},m)
    post('scoped-workspace/reviews/'+sid,{'action':'approve'},h)
    post('reporting-selection',selection)
    assert client.get('/api/v5/scoped-workspace/scenarios/'+sid,headers=m).status_code==200
    assert client.put('/api/v5/users/'+uid+'/scopes',headers=h,json={'unit_ids':[b]}).status_code==200
    assert client.get('/api/v5/scoped-workspace/scenarios/'+sid,headers=m).status_code==404
