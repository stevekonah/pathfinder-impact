from test_v5_security import client,setup_org

def test_trends(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'trend-test')
    def post(path,data):
        r=client.post('/api/v5/'+path,headers=h,json=data); assert r.status_code==200,r.text; return r.json()
    c=post('units',dict(name='Kenya',unit_type='country'))['id']; u=post('units',dict(name='FP',unit_type='programme',parent_id=c))['id']
    for y,n in [(2025,1300),(2026,2600)]:
        sid=post('calculate',dict(project_name='FP',country='Kenya',start_year=y,end_year=y,setup={'comparison_pregnancy_rate':.44},methods=[dict(method_name='Pills',category='short_term',services={str(y):n},units_per_year=13,effectiveness=.91)]))['project']['id']
        post('reporting-selection',dict(unit_id=u,programme='FP',year=y,scenario_id=sid))
    r=client.get('/api/v5/executive-trends?year=2026',headers=h); assert r.status_code==200,r.text
    d=r.json(); assert d['matched_coverage']; assert abs(d['annual_change']['pregnancies_averted']['pct']-100)<1e-8; assert d['points'][0]['annual']['cyp'] is None; assert d['points'][-1]['method_mix'][0]['share_pct']==100
    assert client.get('/api/v5/executive-trends?year=2026').status_code==401
    assert not client.get('/api/v5/executive-trends?year=2025',headers=h).json()['matched_coverage']
