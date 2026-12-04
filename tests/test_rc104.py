from test_v5_security import client,setup_org

def test_hierarchy(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'hierarchy-test')
    def post(path,data,headers=h):
        r=client.post('/api/v5/'+path,headers=headers,json=data); assert r.status_code==200,r.text; return r.json()
    def unit(name,kind,parent=None): return post('units',dict(name=name,unit_type=kind,parent_id=parent))['id']
    a=unit('Kenya','country'); b=unit('Uganda','country'); p=unit('FP','programme',a); q=unit('Other','programme',a)
    payload=dict(project_name='FP',country='Kenya',start_year=2026,end_year=2026,setup={'comparison_pregnancy_rate':.44},methods=[dict(method_name='Pills',category='short_term',services={'2026':1300},units_per_year=13,effectiveness=.91)])
    sid=post('calculate',payload)['project']['id']; post('reporting-selection',dict(unit_id=p,programme='FP',year=2026,scenario_id=sid))
    def get(uid='',headers=h,code=200):
        r=client.get('/api/v5/executive',params={'year':2026,'unit_id':uid},headers=headers); assert r.status_code==code,r.text; return r.json()
    d=get(a); assert d['selected_count']==1; assert d['annual']['pregnancies_averted']>0
    assert {x['id']:x['selected_count'] for x in d['hierarchy']['children']}=={p:1,q:0}
    assert get(b)['annual']['pregnancies_averted'] is None
    assert [x['id'] for x in get(p)['hierarchy']['breadcrumbs']]==[a,p]
    uid=post('users',dict(email='manager@example.org',password='long-test-password',role='country_manager'))['id']
    m={'Authorization':'Bearer '+post('auth/login',dict(organisation_slug='hierarchy-test',email='manager@example.org',password='long-test-password'))['access_token']}
    assert get(headers=m)['selected_count']==0
    assert client.put('/api/v5/users/'+uid+'/scopes',headers=h,json={'unit_ids':[a]}).status_code==200
    d=get(headers=m); assert d['quality'] is None; assert d['selected_count']==1; assert [x['id'] for x in d['hierarchy']['children']]==[a]
    get(b,m,404); get('unknown',h,404)
    assert client.put('/api/v5/users/'+uid+'/scopes',headers=h,json={'unit_ids':[b]}).status_code==200
    get(a,m,404); assert get(headers=m)['selected_count']==0
