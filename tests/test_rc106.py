from test_v5_security import client,setup_org

def test_target_dashboard(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'target-dashboard')
    def post(path,data):
        r=client.post('/api/v5/'+path,headers=h,json=data); assert r.status_code==200,r.text; return r.json()
    c=post('units',dict(name='Kenya',unit_type='country'))['id']; u=post('units',dict(name='FP',unit_type='programme',parent_id=c))['id']
    post('targets',dict(unit_id=c,programme='FP',indicator='pregnancies_averted',year=2026,target=70,unit='count'))
    def get():
        r=client.get('/api/v5/executive-targets?year=2026',headers=h); assert r.status_code==200,r.text; return r.json()['targets'][0]
    assert get()['achievement'] is None
    sid=post('calculate',dict(project_name='FP',country='Kenya',start_year=2026,end_year=2026,setup={'comparison_pregnancy_rate':.44},methods=[dict(method_name='Pills',category='short_term',services={'2026':1300},units_per_year=13,effectiveness=.91)]))['project']['id']
    post('reporting-selection',dict(unit_id=u,programme='FP',year=2026,scenario_id=sid))
    d=get(); assert abs(d['achievement']-35)<1e-8; assert abs(d['achievement_pct']-50)<1e-8; assert d['status']=='below_target'
    assert client.get('/api/v5/executive-targets?year=2026').status_code==401
